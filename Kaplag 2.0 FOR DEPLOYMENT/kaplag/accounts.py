import os
import secrets
import re
import time

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from psycopg.errors import UniqueViolation
from werkzeug.security import check_password_hash, generate_password_hash

from . import db
from .notify import send

bp = Blueprint("accounts", __name__)


def valid_email(value):
    return len(value) <= 150 and bool(re.fullmatch(r"[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+", value))


def report_intent():
    # Only pass known report types through sign-up. Never redirect to a supplied URL.
    status = request.args.get("report")
    return status if status in ("lost", "found") else None


def form(mode):
    return render_template("auth.html", mode=mode, intent=report_intent())


def field(name):
    return request.form.get(name, "").strip()


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email = field("name"), field("email").lower()
        password = request.form.get("password", "")
        if not 1 <= len(name) <= 150 or not valid_email(email) or not 8 <= len(password) <= 128:
            flash("Enter your name, a valid email and an 8–128 character password.", "error")
        else:
            try:
                db.write("INSERT INTO kaplag.users (name, email, password_hash) VALUES (%s, %s, %s)",
                         (name, email, generate_password_hash(password)))
                db.commit()
            except UniqueViolation:
                flash("That email is already registered. Sign in or reset your password.", "error")
            else:
                flash("Your account is ready. Sign in to continue.", "success")
                return redirect(url_for("accounts.login", report=report_intent()))
    return form("register")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = db.one("SELECT id,name,email,password_hash FROM kaplag.users WHERE email=%s",
                      (field("email").lower(),))
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session.permanent = True
            session.update(user_id=user["id"], user_name=user["name"], email=user["email"])
            if report_intent():
                return redirect(url_for("reports.report", status=report_intent()))
            return redirect(url_for("reports.index"))
        flash("Check your email and password and try again.", "error")
    return form("login")


@bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username, password = os.getenv("ADMIN_USERNAME"), os.getenv("ADMIN_PASSWORD")
        entered = request.form.get("password", "").encode()
        if username and password and username == field("username") and secrets.compare_digest(
                entered, password.encode()):
            session.clear()
            session.permanent = True
            session["admin_logged_in"] = True
            return redirect(url_for("admin.dashboard"))
        flash("Unable to sign in with these administrator credentials.", "error")
    return form("admin")


@bp.post("/logout")
@bp.post("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("accounts.login"))


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = field("email").lower()
        if not valid_email(email):
            flash("Enter a valid email address.", "error")
            return form("forgot")
        session.clear()
        session["reset_email"] = email
        user = db.one("SELECT id FROM kaplag.users WHERE email=%s", (email,))
        now = int(time.time())
        if user:
            uid = user["id"]
            prior = db.one("SELECT expires FROM kaplag.password_resets WHERE user_id=%s", (uid,))
            if not prior or prior["expires"] <= now + 540:
                code = f"{secrets.randbelow(1000000):06d}"
                db.write("INSERT INTO kaplag.password_resets (user_id,digest,expires) VALUES (%s,%s,%s) "
                         "ON CONFLICT (user_id) DO UPDATE SET digest=EXCLUDED.digest, "
                         "expires=EXCLUDED.expires, attempts=0",
                         (uid, generate_password_hash(code), now + 600))
                db.commit()
                send(email, "Kaplag password reset",
                     f"Your code is {code}. It expires in 10 minutes. Ignore this if unrequested.")
        flash("If the account exists, check your inbox. Allow a minute before requesting another code.", "info")
        return redirect(url_for("accounts.verify_reset_code"))
    return form("forgot")


@bp.route("/verify-reset-code", methods=["GET", "POST"])
def verify_reset_code():
    if not session.get("reset_email"):
        return redirect(url_for("accounts.forgot_password"))
    if request.method == "POST":
        record = db.one("SELECT r.* FROM kaplag.password_resets r JOIN kaplag.users u ON u.id=r.user_id "
                        "WHERE u.email=%s AND r.expires>%s AND r.attempts<5 FOR UPDATE",
                        (session["reset_email"], int(time.time())))
        if record:
            uid = record["user_id"]
            if check_password_hash(record["digest"], field("code")):
                ticket = secrets.token_urlsafe(32)
                db.write("UPDATE kaplag.password_resets SET digest=%s,attempts=5 WHERE user_id=%s",
                         (generate_password_hash(ticket), uid))
                db.commit()
                session.update(reset_id=uid, ticket=ticket)
                return redirect(url_for("accounts.reset_password"))
            db.write("UPDATE kaplag.password_resets SET attempts=attempts+1 WHERE user_id=%s", (uid,))
            db.commit()
        flash("The code is invalid or expired. Request a new one after five attempts.", "error")
    return form("verify")


@bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    if not session.get("ticket"):
        return redirect(url_for("accounts.forgot_password"))
    if request.method == "POST":
        password = request.form.get("password", "")
        if not 8 <= len(password) <= 128 or password != request.form.get("confirm_password"):
            flash("Use 8–128 characters and enter the same password twice.", "error")
            return form("reset")
        uid = session["reset_id"]
        record = db.one("SELECT digest FROM kaplag.password_resets WHERE user_id=%s AND expires>%s FOR UPDATE",
                        (uid, int(time.time())))
        if not record or not check_password_hash(record["digest"], session["ticket"]):
            session.clear()
            flash("This request expired. Please start again.", "error")
            return redirect(url_for("accounts.forgot_password"))
        db.write("UPDATE kaplag.users SET password_hash=%s WHERE id=%s", (generate_password_hash(password), uid))
        db.write("DELETE FROM kaplag.password_resets WHERE user_id=%s", (uid,))
        db.commit()
        session.clear()
        flash("Password updated. Sign in again.", "success")
        return redirect(url_for("accounts.login"))
    return form("reset")
