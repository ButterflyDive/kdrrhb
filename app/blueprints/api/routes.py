# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""JSON API endpoints for interactive charts, live filtering, and portfolio data."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from flask import Blueprint, current_app, g, jsonify, request

from app.db.connection import get_db
from app.repositories import notification_repo
from app.services import (
    market_service,
    notification_service,
    portfolio_service,
    watchlist_service,
)
from app.services.live_market_engine import LIVE_MARKET_DISCLAIMER, market_engine
from app.utils.decorators import login_required
from app.utils.validators import parse_positive_int

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _with_demo_meta(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "is_demo": True,
        "price_disclaimer": current_app.config["DEMO_DISCLAIMER"],
        "currency": g.current_user["currency"] if getattr(g, "current_user", None) else "INR",
        **payload,
    }


def _decimal_to_float(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, list):
        return [_decimal_to_float(i) for i in obj]
    if isinstance(obj, dict):
        return {k: _decimal_to_float(v) for k, v in obj.items()}
    return obj


@api_bp.route("/portfolio/summary")
@login_required
def portfolio_summary():
    summary = portfolio_service.get_user_portfolio(get_db(), int(g.current_user["id"]))
    return jsonify(_with_demo_meta(_decimal_to_float(summary)))


@api_bp.route("/portfolio/allocation")
@login_required
def portfolio_allocation():
    summary = portfolio_service.get_user_portfolio(get_db(), int(g.current_user["id"]))
    return jsonify(
        _with_demo_meta(
            {
                "by_stock": summary["stock_allocation"],
                "by_sector": summary["sector_allocation"],
                "current_value": float(summary["kpis"]["current_value"]),
                "has_data": len(summary["holdings"]) > 0,
            }
        )
    )


@api_bp.route("/portfolio/performance")
@login_required
def portfolio_performance():
    range_key = request.args.get("range", "6M").strip().upper()
    series = portfolio_service.build_performance_series(
        get_db(),
        int(g.current_user["id"]),
        range_key=range_key,
    )
    return jsonify(_with_demo_meta(series))


@api_bp.route("/stocks")
@login_required
def stocks_list():
    query = request.args.get("q", "").strip()
    sector = request.args.get("sector", "").strip()
    sort_by = request.args.get("sort_by", "symbol").strip().lower()
    sort_dir = request.args.get("sort_dir", "asc").strip().lower()
    page = parse_positive_int(request.args.get("page"), default=1)
    per_page = min(parse_positive_int(request.args.get("per_page"), default=20), 50)

    result = market_service.browse_stocks(
        get_db(),
        query=query,
        sector=sector,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        per_page=per_page,
    )
    return jsonify(_with_demo_meta(_decimal_to_float(result)))


@api_bp.route("/stocks/<symbol>/history")
@login_required
def stock_history(symbol: str):
    conn = get_db()
    stock = market_service.get_stock_detail(conn, symbol)
    if stock is None:
        return (
            jsonify(
                _with_demo_meta(
                    {"error": "not_found", "message": f"Stock '{symbol}' not found."}
                )
            ),
            404,
        )

    range_key = request.args.get("range", "6M").strip().upper()
    series = market_service.get_stock_history_series(conn, int(stock["id"]), range_key=range_key)
    return jsonify(
        _with_demo_meta(
            {
                "symbol": stock["symbol"],
                "company_name": stock["company_name"],
                "current_price": float(stock["current_price"]),
                **series,
            }
        )
    )


@api_bp.route("/watchlist")
@login_required
def watchlist_items():
    items = watchlist_service.get_user_watchlist(get_db(), int(g.current_user["id"]))
    return jsonify(_with_demo_meta({"items": _decimal_to_float(items), "count": len(items)}))


@api_bp.route("/notifications")
@login_required
def notifications_list():
    snap = notification_service.get_header_snapshot(get_db(), int(g.current_user["id"]))
    return jsonify(_with_demo_meta(snap))


@api_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def notification_mark_read(notif_id: int):
    conn = get_db()
    user_id = int(g.current_user["id"])
    updated = notification_repo.mark_read(conn, notif_id, user_id)
    if not updated:
        return jsonify(_with_demo_meta({"error": "not_found", "message": "Notification not found."})), 404
    return jsonify(
        _with_demo_meta(
            {
                "status": "ok",
                "unread_count": notification_repo.count_unread(conn, user_id),
            }
        )
    )


@api_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def notifications_mark_all_read():
    conn = get_db()
    user_id = int(g.current_user["id"])
    count = notification_repo.mark_all_read(conn, user_id)
    return jsonify(_with_demo_meta({"status": "ok", "marked": count, "unread_count": 0}))


def _get_market_snapshot(conn):
    interval = float(current_app.config.get("MARKET_TICK_INTERVAL_SECONDS", 4.0))
    auto_tick = bool(current_app.config.get("LIVE_MARKET_AUTO_TICK", False))
    user_key = f"user:{int(g.current_user['id'])}"
    allowed_poll = market_engine.check_rate_limit(user_key, min_gap_seconds=1.5)

    if auto_tick and allowed_poll:
        return market_engine.advance_tick(conn, interval_seconds=interval)
    return market_engine.get_snapshot(conn, interval_seconds=interval)


@api_bp.route("/market/live")
@login_required
def market_live():
    snap = _get_market_snapshot(get_db())
    return jsonify(
        _with_demo_meta(
            {
                **snap,
                "price_disclaimer": LIVE_MARKET_DISCLAIMER,
            }
        )
    )


@api_bp.route("/market/live-snapshot")
@login_required
def market_live_snapshot():
    conn = get_db()
    user_id = int(g.current_user["id"])
    market_snap = _get_market_snapshot(conn)
    portfolio = _decimal_to_float(portfolio_service.get_user_portfolio(conn, user_id))
    return jsonify(
        _with_demo_meta(
            {
                "price_disclaimer": LIVE_MARKET_DISCLAIMER,
                "market": market_snap,
                "portfolio": portfolio,
                "unread_notifications": notification_repo.count_unread(conn, user_id),
            }
        )
    )
