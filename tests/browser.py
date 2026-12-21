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
    # Use empty sessions to check layout and manifest without touching records.
    preview = browser.new_page(reduced_motion="reduce")
    preview.goto(base + "/", wait_until="networkidle")
    assert preview.evaluate("""document.fonts.check('600 16px "DM Sans"')""")
    assert preview.locator(".still img").evaluate("image => image.naturalWidth > 0")
    devtools = preview.context.new_cdp_session(preview)
    manifest = devtools.send("Page.getAppManifest")
    assert not manifest["errors"], manifest["errors"]
    print("Chromium install diagnostics", devtools.send("Page.getInstallabilityErrors"))
    import base64
    def snapshot(tab, name):
        tab.wait_for_load_state("networkidle")
        shot = base64.b64encode(tab.screenshot(type="jpeg", quality=75)).decode()
        for n in range(0, len(shot), 3600):
            print(f"PROOF{name} " + shot[n:n+3600], flush=True)
    for proof_width in (1366, 360):
        preview.set_viewport_size({"width":proof_width, "height":850})
        snapshot(preview, f"home{proof_width}")
    for test_width in (320, 360, 390, 425, 560, 741, 768, 851, 920, 1024, 1200, 1366, 1600):
        preview.set_viewport_size({"width": test_width, "height": 850})
        dimensions = preview.evaluate("""() => {
            const lines = el => Math.round(el.offsetHeight / parseFloat(getComputedStyle(el).lineHeight));
            const heading = document.querySelector('.hero h1');
            const labels = [...document.querySelectorAll('.choices a')].map(a => {
                const range = new Range();
                range.selectNodeContents(a.lastChild);
                return range.getClientRects().length;
            });
            return [lines(heading), ...labels, document.documentElement.scrollWidth];
        }""")
        print("Heading lines, label lines and page width at", test_width, dimensions)
        assert dimensions == [2, 1, 1, test_width]
    preview.close()
    for width in (360, 1366):
        page = browser.new_page(viewport={"width": width, "height": 850})
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(base + "/")
        inspect(page)
        page.evaluate("navigator.serviceWorker.ready.then(() => true)")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.locator(".mast [data-install]").click()
        page.locator("#install-guide[open]").wait_for()
        page.keyboard.press("Escape")
        page.evaluate("""() => {
            const offer = new Event('beforeinstallprompt', {cancelable: true});
            offer.prompt = () => { window.offered = true };
            window.dispatchEvent(offer);
        }""")
        page.locator(".mast [data-install]").click()
        assert page.evaluate("window.offered")
        page.evaluate("window.dispatchEvent(new Event('appinstalled'))")
        assert page.locator(".mast [data-install]").is_hidden()
        page.context.set_offline(True)
        page.goto(base + "/profile")
        assert page.locator("h1").inner_text() == "You’re offline"
        page.context.set_offline(False)
        page.click("a[href='/']")
        page.wait_for_url(base + "/")
        item_type = "lost" if width == 360 else "found"
        page.locator(f".choices a[href='/login?report={item_type}']").click()
        inspect(page)
        page.get_by_text("Create an account").click()
        page.wait_for_url(base + "/register?report=" + item_type)
        page.get_by_text("Back to sign in").click()
        page.wait_for_url(base + "/login?report=" + item_type)
        page.goto(base + "/login")
        inspect(page)
        snapshot(page, f"login{width}")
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
        snapshot(page, f"board{width}")
        assert page.locator(".banner").is_visible()
        assert page.evaluate("""async () => {
          const paths = await Promise.all((await caches.keys()).map(async key =>
            (await (await caches.open(key)).keys()).map(r => new URL(r.url).pathname)));
          return paths.flat().join() === '/offline.html';
        }""")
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
        snapshot(page, f"profile{width}")
        page.locator(".card").first.click()
        inspect(page)
        page.goto(base + "/choose_admin")
        inspect(page)
        page.click(".signout")
        page.wait_for_url(base + "/login")
        page.goto(base + "/admin/login")
        page.fill("[name=username]", "reviewer")
        page.fill("[name=password]", os.environ["ADMIN_PASSWORD"])
        page.click(".wide")
        page.wait_for_url(base + "/admin")
        inspect(page)
        snapshot(page, f"review{width}")
        page.get_by_role("button", name="Approve").first.click()
        page.goto(base + "/admin/logs")
        inspect(page)
        page.goto(base + "/")
        page.locator(".card").first.wait_for()
        inspect(page)
        assert not errors, errors
        page.close()
    browser.close()
server.shutdown()
