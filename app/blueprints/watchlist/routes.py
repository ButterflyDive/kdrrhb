# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Watchlist blueprint."""

from __future__ import annotations

from urllib.parse import urlparse

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app.db.connection import get_db
from app.repositories import stock_repo, watchlist_repo
from app.services import watchlist_service
from app.utils.decorators import login_required
from app.utils.validators import ValidationError

watchlist_bp = Blueprint("watchlist", __name__, url_prefix="/watchlist")


def _safe_back(fallback: str) -> str:
    ref = request.form.get("next") or request.referrer
    if not ref:
        return fallback
    parsed = urlparse(ref)
    if parsed.netloc and parsed.netloc != request.host:
        return fallback
    if parsed.path.startswith("/"):
        return parsed.path + (f"?{parsed.query}" if parsed.query else "")
    return fallback


@watchlist_bp.route("/")
@login_required
def index():
    conn = get_db()
    user_id = int(g.current_user["id"])
    query = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip().lower()
    sort_by = request.args.get("sort_by", "symbol").strip().lower()
    sort_dir = request.args.get("sort_dir", "asc").strip().lower()

    all_items = watchlist_service.get_user_watchlist(conn, user_id)
    summary = watchlist_service.compute_watchlist_summary(all_items)
    items = watchlist_service.get_user_watchlist(
        conn,
        user_id,
        query=query,
        status=status,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    watched_ids = watchlist_repo.get_watched_stock_ids(conn, user_id)
    available_stocks = [
        s for s in stock_repo.list_all_basic(conn) if int(s["id"]) not in watched_ids
    ]
    return render_template(
        "watchlist/index.html",
        items=items,
        summary=summary,
        filters={"q": query, "status": status},
        sort_by=sort_by,
        sort_dir=sort_dir,
        available_stocks=available_stocks,
    )


@watchlist_bp.route("/add", methods=["POST"])
@login_required
def add():
    conn = get_db()
    user_id = int(g.current_user["id"])
    try:
        item = watchlist_service.add_to_watchlist(
            conn,
            user_id,
            symbol=request.form.get("symbol", ""),
            target_price=request.form.get("target_price"),
            notes=request.form.get("notes", ""),
            ip_address=request.remote_addr or "",
        )
        flash(f"Added {item['symbol']} to your watchlist.", "success")
    except ValidationError as exc:
        flash(exc.message, "error")
    return redirect(_safe_back(url_for("watchlist.index")))


@watchlist_bp.route("/<int:item_id>/update", methods=["POST"])
@login_required
def update(item_id: int):
    conn = get_db()
    user_id = int(g.current_user["id"])
    try:
        item = watchlist_service.update_watchlist_item(
            conn,
            item_id,
            user_id,
            target_price=request.form.get("target_price"),
            notes=request.form.get("notes", ""),
            ip_address=request.remote_addr or "",
        )
        flash(f"Updated watchlist target for {item['symbol']}.", "success")
    except LookupError:
        abort(404)
    except ValidationError as exc:
        flash(exc.message, "error")
    return redirect(url_for("watchlist.index"))


@watchlist_bp.route("/<int:item_id>/delete", methods=["POST"])
@login_required
def delete(item_id: int):
    conn = get_db()
    user_id = int(g.current_user["id"])
    try:
        watchlist_service.remove_from_watchlist(
            conn,
            item_id,
            user_id,
            ip_address=request.remote_addr or "",
        )
        flash("Removed stock from your watchlist.", "info")
    except LookupError:
        abort(404)
    return redirect(_safe_back(url_for("watchlist.index")))
