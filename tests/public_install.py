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
        # Confirm the admin gate and enabled form with an anonymous GET only.
        assert page.locator(".still img").evaluate("el => el.complete && el.naturalWidth > 0")
        assert page.evaluate("""document.fonts.check('600 16px "DM Sans"') &&
            [...document.fonts].some(font => font.status === "loaded" && font.family.includes("DM Sans"))""")
        assert page.locator(".hero h1").inner_text().startswith("Lost something?")
        print("Production homepage, photo and typeface verified")
        result = page.goto("https://kaplag.vercel.app/admin")
        assert result.status == 200 and page.url == "https://kaplag.vercel.app/admin/login"
        assert result.request.redirected_from is not None
        assert page.locator('input[name="username"]').is_visible()
        assert page.locator('input[type="password"]').is_visible()
        assert page.get_by_role("button", name="Sign in as admin").is_enabled()
        assert page.locator(".auth-symbol").is_visible()
        print("Verified admin redirect and enabled sign-in page, HTTP", result.status)
        page.goto("https://kaplag.vercel.app/", wait_until="networkidle")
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
