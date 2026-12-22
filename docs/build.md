# How Kaplag is built

## One service, two ways to open it

- The web app runs on Vercel. Python and Flask route requests in [app.py](../app.py). Jinja renders the HTML in [templates](../templates). CSS, JavaScript, the app icons and the locally hosted DM Sans font live in [public](../public).
- [Accounts](../kaplag/accounts.py) handles sign-in and password resets. [Reports](../kaplag/reports.py) handles search, uploads, and returns. [Admin](../kaplag/admin.py) handles review and activity.
- Flask uses Psycopg to access PostgreSQL on Supabase through the transaction pooler. The private `kaplag` schema stores members, reports, photos, activity and password resets. Database credentials stay in the server environment. The desktop app sends the same HTTPS requests as the browser.
- [The manifest](../public/manifest.webmanifest) supplies the app name, icons, start address and standalone window setting. [The service worker](../public/sw.js) caches the offline notice. Sign-in, search and submissions require a connection.
- [The Windows client](../desktop/Program.cs) uses C# and Windows Forms to open the live HTTPS service in Microsoft Edge WebView2. It provides navigation, an app icon and an isolated sign-in profile. Report and account changes appear in both clients because they use the same server.

## Run or build the web version

For a local server, follow [web setup](web-setup.md) using a new test database. From a Git checkout with Python 3.12, run the following in the repository root.

```sh
python tools/sync_vercel.py --check
python tools/package_web.py
```

The packager uses committed files from HEAD. It places **Kaplag-Web.zip** in `dist`, with only one copy of the web code and a blank configuration example. The full repository also contains the tracked Vercel deployment mirror. After web edits, stage any new runtime files and run `python tools/sync_vercel.py` before committing.

## Build the Windows packages

Use 64-bit Windows, PowerShell 7, a .NET SDK with .NET Framework 4.8 targeting support and WiX Toolset 3.14. Set the WIX environment variable to the WiX installation directory. In the repository root, run the following.

```powershell
pwsh -File .\desktop\Build.ps1
```

The script wraps Kaplag’s existing PNG in a Windows icon, restores the WebView2 SDK from NuGet, compiles the client and stages its supporting files. WiX creates the per-user MSI and Start menu shortcut. The portable ZIP contains the same client and its libraries. Both outputs go in `dist`. Install the [WebView2 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) if it is missing.

The official desktop client always opens [kaplag.vercel.app](https://kaplag.vercel.app/). Developers hosting their own instance must update the HomeUrl constant in the Windows code and rebuild. Never put database passwords inside the client.

## Releases

The [download workflow](../.github/workflows/downloads.yml) builds on Windows and Linux. Windows checks launch both the extracted portable app and an installed copy in temporary profiles, visit public pages and verify the administrator redirect. They also check the shortcut and remove the test installation. The Linux job extracts the web ZIP and tests it independently of the checkout.

To publish a new version, update [desktop/VERSION](../desktop/VERSION) with a higher numeric version and test the changes on the `kaplag-downloads` branch before merging to main. The release job publishes the three packages and SHA-256 checksums in GitHub Releases. Each published version retains its own downloads.
