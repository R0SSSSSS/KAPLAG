"""Run from the repository root after the PostgreSQL test suite."""
import os
import io
from PIL import Image
from threading import Thread
from uuid import uuid4

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from app import app

assert os.getenv("DB_NAME") == "kaplag_test" and os.getenv("DB_HOST") == "127.0.0.1"
os.environ["ADMIN_USERNAME"] = "reviewer"
os.environ["ADMIN_PASSWORD"] = uuid4().hex
server = make_server("127.0.0.1", 0, app, threaded=True)
Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}"


def inspect(page):
    page.wait_for_load_state("networkidle")
    page.locator("h1").first.wait_for()
    result = page.evaluate("""() => ({
      width: innerWidth, scroll: document.documentElement.scrollWidth,
      title: document.querySelector('h1').textContent,
      styles: getComputedStyle(document.documentElement).getPropertyValue('--ink'),
      broken: [...document.images].filter(i => i.hasAttribute('src') && i.complete && !i.naturalWidth).length
    })""")
    print(result)
    assert result["scroll"] <= result["width"] + 1
    assert result["styles"] and not result["broken"]


with sync_playwright() as driver:
    browser = driver.chromium.launch(channel="chrome", headless=True)
    for width in (360, 1366):
        page = browser.new_page(viewport={"width": width, "height": 850})
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(base + "/login")
        inspect(page)
        page.locator(".reveal").click()
        assert page.locator("[name=password]").get_attribute("type") == "text"
        page.get_by_text("Create an account").click()
        inspect(page)
        email = uuid4().hex + "@example.org"
        password = uuid4().hex
        page.fill("[name=name]", "Ana Example")
        page.fill("[name=email]", email)
        page.fill("[name=password]", password)
        page.click(".wide")
        page.wait_for_url(base + "/login")
        page.fill("[name=email]", email)
        page.fill("[name=password]", password)
        page.click(".wide")
        page.wait_for_url(base + "/")
        inspect(page)
        page.click("header a[href='/report']")
        inspect(page)
        upload = io.BytesIO()
        Image.new("RGB", (200, 150), "indigo").save(upload, "PNG")
        page.set_input_files("[name=image]", {"name":"item.png", "mimeType":"image/png",
                                               "buffer":upload.getvalue()})
        page.wait_for_function("document.querySelector('#preview').naturalWidth === 200")
        inspect(page)
        page.fill("[name=title]", "Canvas backpack")
        page.select_option("[name=category]", label="Bags")
        page.fill("[name=location]", "Main library")
        page.click("form.stack button.btn")
        page.wait_for_url(base + "/profile")
        inspect(page)
        page.locator(".card").first.click()
        inspect(page)
        page.click(".signout")
        page.wait_for_url(base + "/login")
        page.goto(base + "/admin/login")
        page.fill("[name=username]", "reviewer")
        page.fill("[name=password]", os.environ["ADMIN_PASSWORD"])
        page.click(".wide")
        page.wait_for_url(base + "/admin")
        inspect(page)
        page.get_by_role("button", name="Approve").first.click()
        page.goto(base + "/")
        page.locator(".card").first.wait_for()
        inspect(page)
        assert not errors, errors
        page.close()
    browser.close()
server.shutdown()
