from flask import Blueprint, flash, redirect, render_template, request, url_for
from . import db

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.get("")
def dashboard():
    view = request.args.get("view", "pending")
    filters = {"pending": "approved=FALSE AND claimed=FALSE", "live": "approved=TRUE AND claimed=FALSE",
               "closed": "claimed=TRUE", "all": "1=1"}
    if view not in filters:
        view = "pending"
    items = db.rows("SELECT * FROM kaplag.items WHERE " + filters[view] + " ORDER BY reported_at DESC")
    return render_template("admin.html", items=items, view=view)


@bp.get("/logs")
def logs():
    entries = db.rows("SELECT * FROM kaplag.logs ORDER BY recorded_at DESC LIMIT 250")
    return render_template("logs.html", entries=entries)


@bp.post("/approve/<int:item_id>")
def approve(item_id):
    if db.write("UPDATE kaplag.items SET approved=TRUE WHERE id=%s AND approved=FALSE AND claimed=FALSE", (item_id,)):
        db.log("Approved report", "ADMIN", item_id)
        db.commit()
        flash("Approved. This report is now on the board.", "success")
    else:
        flash("This report is no longer pending.", "info")
    return redirect(url_for("admin.dashboard"))


@bp.post("/delete/<int:item_id>")
def delete(item_id):
    item = db.one("SELECT image FROM kaplag.items WHERE id=%s FOR UPDATE", (item_id,))
    if item:
        db.write("DELETE FROM kaplag.items WHERE id=%s", (item_id,))
        if item["image"]:
            db.write("DELETE FROM kaplag.item_photos WHERE filename=%s", (item["image"],))
        db.log("Deleted report", "ADMIN", item_id)
        db.commit()
        flash("Report removed.", "success")
    return redirect(url_for("admin.dashboard", view="all"))
