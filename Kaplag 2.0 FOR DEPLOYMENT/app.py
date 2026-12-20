"""Vercel discovers the Flask application at the project root."""
import os
import secrets
from datetime import timedelta

from flask import Flask, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from psycopg import Error as DatabaseError

from kaplag import accounts, admin, db, reports
from kaplag.notify import mail

deployed = os.getenv("VERCEL") == "1"
if not deployed:
    from dotenv import load_dotenv
    load_dotenv()

app = Flask(__name__, static_folder="public", static_url_path="")
secret = os.getenv("SECRET_KEY")
configured = bool(secret and all(os.getenv(k) for k in ("DB_HOST", "DB_USER", "DB_PASSWORD")))
app.config["SETUP_PENDING"] = deployed and not configured


def flag(name, default="false"):
    return os.getenv(name, default).lower() in ("true", "1", "yes")


def mail_config():
    # Optional SMTP settings must not prevent Flask from handling web requests.
    raw = (os.getenv("MAIL_PORT") or "").strip()
    try:
        port = int(raw or "587")
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        app.logger.warning("Invalid MAIL_PORT. Email delivery is disabled until corrected.")
        return None, 587
    return os.getenv("MAIL_SERVER"), port


mail_server, mail_port = mail_config()
app.config.update(
    SECRET_KEY=secret or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=4 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=deployed,
    SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    MAIL_SERVER=mail_server, MAIL_PORT=mail_port,
    MAIL_USERNAME=os.getenv("MAIL_USERNAME"), MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_DEFAULT_SENDER=os.getenv("MAIL_DEFAULT_SENDER") or os.getenv("MAIL_USERNAME"),
    MAIL_USE_SSL=flag("MAIL_USE_SSL"),
    MAIL_USE_TLS=flag("MAIL_USE_TLS", "true") and not flag("MAIL_USE_SSL"),
    SUPPORT_EMAIL=os.getenv("SUPPORT_EMAIL"), SUPPORT_EMAIL_2=os.getenv("SUPPORT_EMAIL_2")
)
mail.init_app(app)
app.teardown_appcontext(db.close)
for module in (accounts, reports, admin):
    app.register_blueprint(module.bp)


@app.before_request
def require_login():
    if request.endpoint is None or request.endpoint == "static":
        return
    if app.config["SETUP_PENDING"] and request.method not in ("GET", "HEAD", "OPTIONS"):
        return render_template("error.html", code=503, message="Sign-in is paused until setup is complete."), 503
    if request.blueprint == "accounts":
        return
    if request.blueprint == "admin":
        if not session.get("admin_logged_in"):
            return redirect(url_for("accounts.admin_login"))
    elif not (session.get("user_id") or session.get("admin_logged_in")):
        return redirect(url_for("accounts.login"))


CSRFProtect(app)


@app.after_request
def privacy(response):
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    return response


@app.errorhandler(DatabaseError)
def unavailable(error):
    # Only return fixed support codes. Driver messages may include connection details.
    detail = str(error).lower()
    if "invalid db_host" in detail or "missing postgresql" in detail:
        reason = "DB01"
    elif "tenant or user not found" in detail:
        reason = "DB02"
    elif error.sqlstate == "28P01" or "password authentication failed" in detail:
        reason = "DB03"
    elif error.sqlstate in {"42501", "42P01", "3F000", "3D000"}:
        reason = "DB04"
    elif "resolve" in detail or "translate host" in detail or "name or service" in detail:
        reason = "DB05"
    else:
        reason = "DB00"
    app.logger.error("PostgreSQL %s (%s, SQLSTATE %s)", type(error).__name__, reason,
                     error.sqlstate or "unavailable")
    return render_template("error.html", code=503,
                           message=f"We can’t reach the records right now. Please try again later. ({reason})"), 503


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
def problem(error):
    messages = {400: "Please refresh the form and try again.", 403: "You can’t open this page.",
                404: "This page or report isn’t available.", 413: "Choose a photo under 3 MB."}
    return render_template("error.html", code=error.code, message=messages[error.code]), error.code


if __name__ == "__main__":
    app.run()
