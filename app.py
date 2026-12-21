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
        if request.endpoint == "reports.index":
            return render_template("landing.html", landing=True)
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


def database_error_code(error):
    """Map PostgreSQL and Supavisor failures to fixed, non-sensitive support codes."""
    detail = str(error).lower()
    state = error.sqlstate or ""

    def mentions(*fragments):
        return any(fragment in detail for fragment in fragments)

    if mentions("invalid db_host", "missing postgresql", "invalid connection option"):
        return "DB01"
    if mentions("tenant or user not found", "tenant not found", "user not found", "invalid tenant"):
        return "DB02"
    if mentions("circuit breaker", "too many authentication", "temporarily banned", "too many failed"):
        return "DB06"
    if mentions("project is paused", "tenant is paused", "database is paused"):
        return "DB07"
    if state == "28P01" or mentions("password authentication failed", "wrong password",
                                      "invalid password", "password is incorrect"):
        return "DB03"
    if state == "3D000" or ("database " in detail and "does not exist" in detail):
        return "DB08"
    if state == "42501" or mentions("permission denied", "insufficient privilege", "row-level security"):
        return "DB09"
    if state in {"42P01", "3F000", "42703"}:
        return "DB04"
    if mentions("resolve", "translate host", "name or service", "getaddrinfo"):
        return "DB05"
    if state == "53300" or mentions("max client", "maxclients", "too many connections",
                                     "pool size", "connection slots", "max client connections"):
        return "DB10"
    if mentions("timed out", "timeout", "deadline exceeded"):
        return "DB11"
    if mentions("network is unreachable", "no route to host", "cannot assign requested address"):
        return "DB12"
    if mentions("connection refused", "actively refused"):
        return "DB13"
    if mentions("ssl", "tls", "certificate verify"):
        return "DB14"
    if mentions("scram", "sasl", "server signature"):
        return "DB15"
    if state.startswith("28") or mentions("authentication", "auth failed", "not permitted to log in"):
        return "DB16"
    if mentions("server closed", "reset by peer", "unexpected eof", "connection is closed"):
        return "DB17"
    if state.startswith("08") or mentions("connection failed"):
        return "DB18"
    if state.startswith("23"):
        return "DB19"
    if state.startswith("42"):
        return "DB20"
    return "DB00"


@app.errorhandler(DatabaseError)
def unavailable(error):
    reason = database_error_code(error)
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
