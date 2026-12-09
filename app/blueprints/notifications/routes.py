# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Notifications blueprint: history page, mark-read, mark-all-read, delete."""

from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app.db.connection import get_db
from app.repositories import notification_repo
from app.utils.decorators import login_required
from app.utils.validators import parse_positive_int

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications_bp.route("/")
@login_required
def index():
    conn = get_db()
    user_id = int(g.current_user["id"])
    category = request.args.get("category", "").strip().lower()
    status = request.args.get("status", "").strip().lower()
    page = parse_positive_int(request.args.get("page"), default=1)
    per_page = 15

    items, total = notification_repo.list_paginated(
        conn,
        user_id,
        category=category,
        status=status,
        page=page,
        per_page=per_page,
    )
    unread_count = notification_repo.count_unread(conn, user_id)
    total_pages = max(1, (total + per_page - 1) // per_page)
    return render_template(
        "notifications/index.html",
        notifications=items,
        total=total,
        unread_count=unread_count,
        page=page,
        total_pages=total_pages,
        filters={"category": category, "status": status},
    )


@notifications_bp.route("/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id: int):
    updated = notification_repo.mark_read(get_db(), notif_id, int(g.current_user["id"]))
    if not updated:
        abort(404)
    flash("Notification marked as read.", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    count = notification_repo.mark_all_read(get_db(), int(g.current_user["id"]))
    flash(f"Marked {count} notification(s) as read.", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/<int:notif_id>/delete", methods=["POST"])
@login_required
def delete(notif_id: int):
    deleted = notification_repo.delete_notification(get_db(), notif_id, int(g.current_user["id"]))
    if not deleted:
        abort(404)
    flash("Notification deleted.", "info")
    return redirect(url_for("notifications.index"))
