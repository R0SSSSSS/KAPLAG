# Kaplag · Lost and found

The existing Vercel project uses **`Kaplag 2.0 FOR DEPLOYMENT`** as its Root Directory. That folder now contains the full Flask runtime, templates, assets and dependencies with no links to the parent directory. The repository root also works for local development and new projects.

## Choosing the right build

Use the latest successful **kaplag-vercel** deployment. Commit `72cfb6e` predates the deployment folder. Retrying that specific deployment builds its old snapshot again. Check the commit on the deployment details page before opening the preview.

## Updating the deployment folder

Edit the root source and stage any new source files in Git. Run `python tools/sync_vercel.py` and include the generated folder in the same commit. Remove any obsolete generated files identified by the check. CI compares the two trees and tests the deployment folder in isolation.

## What changed

- A responsive board combines keyword search, category selection and lost/found filters. The report form previews photos and shows which contact details will be shared.
- Members can track pending, approved and closed reports. Closing a report requires confirmation. The first successful claim closes the report. As in Kaplag 2.0 the parties verify ownership themselves.
- Administrators can review the pending queue, switch between status views, approve or delete listings and inspect the latest 250 log entries.
- Flask blueprints separate accounts, reports and moderation. Templates share layout and controls. The interface uses local CSS, JavaScript and SVG assets.
- New photos are resized and stored in MySQL. The server checks report visibility before sending an image. Reports and claims commit before the app tries email delivery.
- The app never creates or alters database tables during a request. The branch excludes previous uploaded images, older app copies and server-specific deployment files. The original versions remain on main.

## Vercel setup

1. Use branch `kaplag-vercel`. Keep the existing project's Root Directory set to `Kaplag 2.0 FOR DEPLOYMENT`. Use Flask auto-detection and leave build and output overrides empty. For a new project either this folder or the repository root works.
2. Use an external MySQL 8 database reachable from Vercel. For an **empty** database, select it in your SQL client and execute [db_init.sql](db_init.sql) once. For an existing database, first follow [the upgrade guide](docs/upgrade.md). Use a separate database and mail sandbox for previews.
3. Copy the variable **names** from [.env.example](.env.example) into the matching Vercel environment and set their values privately. Configure Preview and Production separately. Redeploy after changes.
4. Test registration, login, a report with a photo, admin approval, search, a return and password recovery in Preview. Only promote after verifying the target database, SMTP and support addresses. No data migration runs on deployment.

| Variable | Purpose |
| --- | --- |
| SECRET_KEY | Required. Use a different stable random value for each environment. Generate one locally with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD | MySQL connection. Default port 3306. Use a non-empty password. |
| DB_SSL_CA | Optional path to a trusted CA bundle in the deployment for MySQL certificate and hostname verification. Follow the database provider’s TLS instructions. |
| ADMIN_USERNAME, ADMIN_PASSWORD | Set both to enable the admin login. No built-in admin password. |
| MAIL_SERVER, MAIL_PORT, MAIL_USERNAME, MAIL_PASSWORD | SMTP settings for account recovery and notifications. Default port 587. |
| MAIL_USE_TLS, MAIL_USE_SSL | Use true and false for STARTTLS, or false and true for implicit TLS on the corresponding provider port. |
| MAIL_DEFAULT_SENDER | A verified sender address. Defaults to MAIL_USERNAME. |
| SUPPORT_EMAIL, SUPPORT_EMAIL_2 | Optional support team addresses shown on Help. |

Without the required database variables or SECRET_KEY, a Vercel deployment displays a preview-only notice and blocks submissions. Without functioning SMTP, password reset codes cannot be delivered. A successful build does not establish a database connection.

## Local development

Use Python 3.12. From the repository root, create a virtual environment, activate it, then run the following commands after configuring a private `.env` and a local MySQL database.

```sh
python -m pip install -r requirements.txt
python -m flask --app app run
```

Open http://127.0.0.1:5000/login. Admin sign-in is at /admin/login. Photos accept JPEG, PNG, WebP or GIF up to 3 MB and 20 megapixels. GIF uploads use the first frame. Output is JPEG, at most 1440 pixels on the longest side.

## Checks

Run `python -m unittest discover -s tests -v`. The public screen tests need no database. The integration tests populate a disposable local MySQL database only when DB_HOST is 127.0.0.1 or localhost and DB_NAME is kaplag_test. Never point tests at live data.

The branch workflow uses a temporary MySQL service, checks JavaScript syntax and exercises mobile and desktop layouts with Playwright and Chrome. The preview probe reports public GET responses only. Vercel access protection can require the project owner's sign-in.
