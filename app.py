"""Vercel discovers the Flask application at the project root."""
import os
import secrets
from datetime import timedelta

from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from mysql.connector import Error as DatabaseError

from kaplag import accounts, admin, db, reports
from kaplag.notify import mail

load_dotenv()
app = Flask(__name__, static_folder="public", static_url_path="")
deployed = os.getenv("VERCEL") == "1"
secret = os.getenv("SECRET_KEY")
configured = bool(secret and all(os.getenv(k) for k in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")))
app.config["SETUP_PENDING"] = deployed and not configured


def flag(name, default="false"):
    return os.getenv(name, default).lower() in ("true", "1", "yes")


app.config.update(
    SECRET_KEY=secret or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=4 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=deployed,
    SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    MAIL_SERVER=os.getenv("MAIL_SERVER"),
    MAIL_PORT=int(os.getenv("MAIL_PORT") or 587),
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
    app.logger.error("Database error %s", error.errno)
    return render_template("error.html", code=503,
                           message="We can’t reach the records right now. Please try again later."), 503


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
