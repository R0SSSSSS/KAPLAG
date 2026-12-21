"""Check the public HTTPS app in a temporary regular Chrome profile, without signing in."""
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright


with TemporaryDirectory() as profile, sync_playwright() as playwright:
    context = playwright.chromium.launch_persistent_context(profile, channel="chrome", headless=True)
    try:
        page = context.pages[0]
        page.goto("https://kaplag.vercel.app/", wait_until="networkidle")
        page.wait_for_function("!!navigator.serviceWorker.controller", timeout=15000)
        assert page.locator(".mast [data-install]").is_visible()
        devtools = context.new_cdp_session(page)
        manifest = devtools.send("Page.getAppManifest")
        assert not manifest["errors"], manifest["errors"]
        errors = devtools.send("Page.getInstallabilityErrors")["installabilityErrors"]
        print("Live Chrome installability errors:", errors)
        assert not errors
        context.set_offline(True)
        page.reload()
        assert page.locator("h1").inner_text() == "You’re offline"
        context.set_offline(False)
        page.click("a[href='/']")
        page.locator(".hero").wait_for()
        print("Production offline notice and reconnection passed")
    finally:
        context.close()
