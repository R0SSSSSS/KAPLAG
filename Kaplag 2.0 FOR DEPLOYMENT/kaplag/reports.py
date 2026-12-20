import io
import uuid
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, send_file, send_from_directory, session, url_for)

from . import db
from .accounts import field, valid_email
from .notify import send

bp = Blueprint("reports", __name__)
CATEGORIES = ("Electronics", "Documents", "Keys", "Wallet", "Clothing", "Jewelry",
              "Bags", "Books", "Other")


@bp.get("/")
def index():
    q = request.args.get("q", "").strip()[:120]
    status = request.args.get("status", "")
    category = request.args.get("category", "")
    sql = "SELECT * FROM kaplag.items WHERE approved=TRUE AND claimed=FALSE"
    args = []
    if status in ("lost", "found"):
        sql += " AND status=%s"
        args.append(status)
    else:
        status = ""
    if category in CATEGORIES:
        sql += " AND category=%s"
        args.append(category)
    else:
        category = ""
    if q:
        sql += " AND (title ILIKE %s OR description ILIKE %s OR location ILIKE %s)"
        args.extend([f"%{q}%"] * 3)
    items = db.rows(sql + " ORDER BY reported_at DESC, id DESC", tuple(args))
    return render_template("board.html", items=items, status=status, q=q,
                           category=category, categories=CATEGORIES)


@bp.get("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("admin.dashboard"))
    items = db.rows("SELECT * FROM kaplag.items WHERE user_id=%s ORDER BY reported_at DESC",
                    (session["user_id"],))
    return render_template("profile.html", items=items)


def photo_bytes(upload):
    from PIL import Image, ImageOps
    data = upload.read(3 * 1024 * 1024 + 1)
    if len(data) > 3 * 1024 * 1024:
        raise ValueError
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "GIF", "WEBP")) as image:
        if image.width * image.height > 20000000:
            raise ValueError
        image.thumbnail((1440, 1440))
        output = io.BytesIO()
        ImageOps.exif_transpose(image).convert("RGB").save(output, "JPEG", quality=85)
        return output.getvalue()


@bp.route("/report", methods=["GET", "POST"])
def report():
    if not session.get("user_id"):
        abort(403)
    if request.method == "POST":
        title, category, status = field("title"), field("category"), field("status")
        location, description = field("location"), field("description")
        name, email = field("reporter_name"), field("reporter_contact")
        if not (1 <= len(title) <= 255 and 1 <= len(location) <= 255
                and 1 <= len(name) <= 150 and valid_email(email) and len(description) <= 3000
                and category in CATEGORIES and status in ("lost", "found")):
            flash("Check the item details and contact information.", "error")
            return render_template("report.html", categories=CATEGORIES), 400

        upload = request.files.get("image")
        filename = None
        if upload and upload.filename:
            try:
                from PIL import Image
            except (ImportError, OSError):
                current_app.logger.exception("Unable to load the image processor")
                flash("Photo processing is temporarily unavailable. You can submit without a photo.", "error")
                return render_template("report.html", categories=CATEGORIES), 503
            try:
                photo = photo_bytes(upload)
            except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
                flash("Select a JPG, PNG, GIF or WebP up to 3 MB and 20 megapixels.", "error")
                return render_template("report.html", categories=CATEGORIES), 400
            filename = uuid.uuid4().hex + ".jpg"
            db.write("INSERT INTO kaplag.item_photos (filename,content) VALUES (%s,%s)", (filename, photo))
        item_id = db.one(
            "INSERT INTO kaplag.items (title,description,category,status,location,reporter_name,"
            "reporter_contact,image,user_id,approved) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,FALSE) RETURNING id",
            (title, description, category, status, location, name, email, filename, session["user_id"]))["id"]
        db.log("Submitted report", session["user_name"], item_id)
        db.commit()
        send(email, "Kaplag report submitted", f"Your report for {title} is awaiting review.")
        flash("Report submitted. It will appear on the board after approval.", "success")
        return redirect(url_for("reports.profile"))
    return render_template("report.html", categories=CATEGORIES)


def visible_item(column, value):
    sql = "SELECT * FROM kaplag.items WHERE " + column + "=%s"
    args = [value]
    if not session.get("admin_logged_in"):
        sql += " AND (approved=TRUE OR user_id=%s)"
        args.append(session["user_id"])
    return db.one(sql, tuple(args)) or abort(404)


@bp.get("/item/<int:item_id>")
def detail(item_id):
    return render_template("item.html", item=visible_item("id", item_id))


@bp.get("/uploads/<path:filename>")
def uploaded_file(filename):
    visible_item("image", filename)
    row = db.one("SELECT content FROM kaplag.item_photos WHERE filename=%s", (filename,))
    if row:
        return send_file(io.BytesIO(row["content"]), mimetype="image/jpeg")
    # Compatibility with private legacy photos restored outside public/.
    return send_from_directory(Path(current_app.root_path) / "legacy_uploads", filename)


@bp.route("/claim/<int:item_id>", methods=["GET", "POST"])
def claim(item_id):
    if not session.get("user_id"):
        abort(403)
    item = visible_item("id", item_id)
    if not item["approved"] or item["claimed"]:
        flash("This report is not available for a claim.", "info")
        return redirect(url_for("reports.detail", item_id=item_id))
    if request.method == "POST":
        name = field("claimant_name")
        if not 1 <= len(name) <= 150 or not request.form.get("confirmed"):
            flash("Enter your name and confirm you’re ready to close this report.", "error")
            return render_template("claim.html", item=item), 400
        changed = db.write("UPDATE kaplag.items SET claimed=TRUE,claimant_name=%s,claimed_at=NOW() "
                           "WHERE id=%s AND claimed=FALSE AND approved=TRUE", (name, item_id))
        if changed:
            db.log("Closed report", session["user_name"], item_id)
            db.commit()
            sent = send(item["reporter_contact"], "Kaplag report closed",
                        f"{name} closed the report for {item['title']}. Verify ownership before handover.")
            flash("Report closed. Verify ownership before handover.", "success")
            if not sent:
                flash("Email was not delivered. Contact the reporter directly.", "info")
        else:
            flash("This report is no longer available.", "info")
        return redirect(url_for("reports.detail", item_id=item_id))
    return render_template("claim.html", item=item)


@bp.get("/portfolio")
@bp.get("/choose_admin")
@bp.get("/admin1_help")
@bp.get("/admin2_help")
def support():
    return render_template("support.html")
