# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Dashboard blueprint."""

from __future__ import annotations

from flask import Blueprint, g, render_template

from app.db.connection import get_db
from app.repositories import audit_repo, stock_repo, transaction_repo
from app.services import portfolio_service, watchlist_service
from app.utils.decorators import login_required

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


@dashboard_bp.route("/")
@login_required
def index():
    conn = get_db()
    user_id = int(g.current_user["id"])
    summary = portfolio_service.get_user_portfolio(conn, user_id)
    recent_transactions = transaction_repo.list_recent_for_user(conn, user_id, limit=6)
    watchlist_items = watchlist_service.get_user_watchlist(conn, user_id)[:4]
    recent_activities = audit_repo.list_for_user(conn, user_id, limit=6)
    latest_update = stock_repo.get_latest_price_update(conn)

    return render_template(
        "dashboard/index.html",
        kpis=summary["kpis"],
        holdings=summary["holdings"],
        top_holdings=summary["top_holdings"],
        best_performer=summary["best_performer"],
        worst_performer=summary["worst_performer"],
        comparison_series=summary["comparison_series"],
        closed_positions=summary["closed_positions"],
        stock_allocation=summary["stock_allocation"],
        sector_allocation=summary["sector_allocation"],
        recent_transactions=recent_transactions,
        recent_activities=recent_activities,
        watchlist_preview=watchlist_items,
        latest_price_update=latest_update,
    )
