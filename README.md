# Kaplag · Community lost and found

[Open Kaplag](https://kaplag.vercel.app/) · [All releases](https://github.com/R0SSSSSS/KAPLAG/releases) · [How it works](docs/build.md)

Search lost and found reports, post an item, and arrange its return. Members sign in to see the board. An administrator reviews reports before they appear.

## Download Kaplag

| Choose a version | How to use it |
| --- | --- |
| [Windows installer · x64](https://github.com/R0SSSSSS/KAPLAG/releases/latest/download/Kaplag-Windows-x64.msi) | Run the MSI, then open **Kaplag** from the Start menu. |
| [Windows portable · x64](https://github.com/R0SSSSSS/KAPLAG/releases/latest/download/Kaplag-Windows-Portable-x64.zip) | Extract the whole ZIP. Run **Kaplag.exe** inside the Kaplag folder. |
| [Web app source · ZIP](https://github.com/R0SSSSSS/KAPLAG/releases/latest/download/Kaplag-Web.zip) | For developers hosting a separate copy. Extract it and follow the enclosed README. |
| [Install through a browser](https://kaplag.vercel.app/) | Use **Install app** on the homepage or **Install Kaplag** in Help. On iPhone, use Safari’s Share menu and **Add to Home Screen**. |

Windows builds use the live website and require 64-bit Windows 10 or 11, .NET Framework 4.8, [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) and internet access. Sign in with your usual Kaplag account. Your desktop session is separate from your browser.

The Windows files are unsigned. Compare the download with [SHA256SUMS.txt](https://github.com/R0SSSSSS/KAPLAG/releases/latest/download/SHA256SUMS.txt) using PowerShell, for example `Get-FileHash .\Kaplag-Windows-x64.msi -Algorithm SHA256`. If your device requires a signed installer, use the browser version.

## Build and host your own copy

Read the [architecture and build guide](docs/build.md) for the Windows and web builds. Only developers running a separate server need the database steps below. The official Windows app and browser installation already connect to Kaplag.

Kaplag uses the Flask sign-in screens, Werkzeug password hashes, admin moderation and recovery emails. PostgreSQL stores the data, including photos. Member accounts live in `kaplag.users`. Supabase Auth and Storage are separate services and are not used here.

## 1. Create a test database

1. In the [Supabase dashboard](https://supabase.com/dashboard), create a **new project** for testing. Save the owner password privately.
2. Open [db_init.sql](db_init.sql) on this branch, choose **Raw**, and copy the full file. In the project's SQL Editor, start a new query. Run the full script once as the database owner, including the final SELECT.
3. Save the result row's **DB_PASSWORD** and **SECRET_KEY** in a password manager. They are newly generated credentials for this installation. Keep the results private. Do not post screenshots of them or paste them into Git.
4. Click **Connect** and choose **Transaction pooler**. Copy the host and project reference. For a displayed username such as `postgres.abcdefghijkl`, the Kaplag username is `kaplag_app.abcdefghijkl`. Keep the suffix.

The script creates a private schema, a limited login role and five tables. It stops if the schema or role already exists. It does not transfer MySQL data. See [existing data and credential recovery](docs/upgrade.md) if needed.

## 2. Configure the Vercel preview

In your Vercel project's environment settings, add the following values to **Preview**, scoped to your test branch. Keep Production values separate.

| Name | Where to get the value |
| --- | --- |
| DB_HOST | Transaction pooler host alone, usually ending in .pooler.supabase.com |
| DB_USER | kaplag_app. followed by the project reference |
| DB_PASSWORD | DB_PASSWORD from the SQL result |
| SECRET_KEY | SECRET_KEY from the SQL result |
| DB_PORT | Optional. Defaults to 6543 |
| DB_NAME | Optional. Defaults to postgres |

Enter individual values without quotes. A project URL, API key or whole connection string is not a hostname. The app connects using Psycopg, requires TLS for remote hosts and disables automatic prepared statements for the shared transaction pooler. DB_SSL_CA can point to a trusted CA bundle for full certificate and hostname verification.

Open **Deployments**, select the latest deployment of this branch, and redeploy it after saving settings. The existing root directory `Kaplag 2.0 FOR DEPLOYMENT` is supported. The repository root also works.

## 3. Verify before promoting

- The login page should have an enabled button. Register a test account, sign out and sign in again. A preview-only notice means at least one of the four required values is absent. An error reaching records means the database connection or schema needs attention.
- For moderation, set ADMIN_USERNAME and ADMIN_PASSWORD privately. Submit a report, approve it at /admin/login and check it from a second account. Verify search, photo visibility and closing a report.
- For email and password recovery, configure MAIL_SERVER, MAIL_PORT, MAIL_USERNAME, MAIL_PASSWORD and MAIL_DEFAULT_SENDER with an SMTP provider. Set MAIL_USE_TLS or MAIL_USE_SSL for the provider. SUPPORT_EMAIL and SUPPORT_EMAIL_2 are optional.
- Production is a separate decision. Use a separate production database and credentials, validate any data migration, and only then deploy the PostgreSQL version to production. Never use production data for automated tests.

## Development and tests

Python 3.12 is the target. Copy .env.example to a private .env. For a disposable local PostgreSQL instance set DB_HOST=127.0.0.1, DB_PORT=5432, DB_NAME=kaplag_test and DB_USER=kaplag_app. Initialize with the SQL script once and add the two generated values. Local connections to loopback outside Vercel do not require TLS.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m flask --app app run
```

The tests insert synthetic records only on a disposable loopback database named kaplag_test. The workflow starts fresh PostgreSQL 17, checks role privileges, runs the Flask suite with the app account, tests mobile and desktop Chrome, and loads a function packaged with Vercel’s Python builder. A passing workflow does not test your hosted credentials.

Edit root source files, stage any new files and run `python tools/sync_vercel.py`. Commit the deployment directory in the same change. CI checks that the two match.

[Supabase connection guidance](https://supabase.com/docs/guides/database/connecting-to-postgres) · [Vercel environment settings](https://vercel.com/docs/environment-variables/managing-environment-variables)
