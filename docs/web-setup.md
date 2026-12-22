# Kaplag web app

The live service is at [kaplag.vercel.app](https://kaplag.vercel.app/). For personal installation open that link and choose **Install app**. This ZIP is the Python source for running your own instance.

## Run a separate instance

1. Extract the ZIP. Install Python 3.12. Open a terminal in the folder that contains `app.py`.
2. Create a **new, empty** Supabase project. Run `db_init.sql` once in the SQL Editor. Save the returned DB_PASSWORD and SECRET_KEY privately. Never run initialization on a working Kaplag database.
3. Copy `.env.example` to `.env`. Fill in DB_HOST with the transaction pooler hostname, DB_PORT with 6543, DB_NAME with postgres and DB_USER with `kaplag_app.YOUR_PROJECT_REF`. Use the generated app role password and secret key. Keep this file private.
4. Set ADMIN_USERNAME and ADMIN_PASSWORD if you need moderation. Set MAIL_SERVER, MAIL_PORT, MAIL_USERNAME, MAIL_PASSWORD, MAIL_DEFAULT_SENDER and the appropriate TLS or SSL option for password reset emails.
5. Run these commands in PowerShell on Windows.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run
```

On macOS or Linux use `python3.12 -m venv .venv` and replace the executable in the next two commands with `.venv/bin/python`. Open [localhost](http://127.0.0.1:5000) for development. The Flask development server is for local use only.

## Deploy

Use the extracted directory containing `app.py` as the Vercel project root. Configure the same variables in Vercel before deploying. Keep real secrets, test data and uploads out of source control. The browser installs from the HTTPS site. Desktop builds from the official repository open the official site.

The ZIP includes source files and the setup schema. It has no production accounts, photos uploaded by members, or database credentials. See `docs/upgrade.md` for previous installations.
