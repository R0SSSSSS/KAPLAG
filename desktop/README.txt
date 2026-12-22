KAPLAG  |  Windows desktop

Open Kaplag from Start after installing the MSI. For the portable build, extract the entire ZIP to a folder and run Kaplag.exe. Keep its supporting files together.

Requires 64-bit Windows 10 or 11, .NET Framework 4.8, Microsoft Edge WebView2 Evergreen Runtime and an internet connection. If prompted, obtain the runtime from Microsoft.
https://developer.microsoft.com/microsoft-edge/webview2/

The desktop window opens https://kaplag.vercel.app/ using WebView2. Sign in with your existing account. No database setup or API keys are required. The site updates automatically. Download new Windows client versions from https://github.com/R0SSSSSS/KAPLAG/releases

The Windows build is unsigned. Check the SHA256SUMS.txt file provided with the release. If your device requires signed software, install the web app through your browser instead.

Your desktop session is separate from your normal browser. Sign out before leaving a shared computer. Uninstalling removes the app and keeps the local WebView2 profile in %LOCALAPPDATA%\Kaplag\BrowserData. Remove this folder while Kaplag is closed to clear local sign-ins. Your online account and reports stay on the server.
