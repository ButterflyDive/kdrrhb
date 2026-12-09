# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Stock explorer blueprint: search, sector filter, sort, paginate, detail view."""

from __future__ import annotations

from flask import Blueprint, abort, current_app, g, render_template, request

from app.db.connection import get_db
from app.repositories import transaction_repo, watchlist_repo
from app.services import market_service, portfolio_service
from app.utils.decorators import login_required
from app.utils.validators import parse_positive_int

stocks_bp = Blueprint("stocks", __name__, url_prefix="/stocks")


@stocks_bp.route("/")
@login_required
def index():
    conn = get_db()
    user_id = int(g.current_user["id"])
    query = request.args.get("q", "").strip()
    sector = request.args.get("sector", "").strip()
    sort_by = request.args.get("sort_by", "symbol").strip().lower()
    sort_dir = request.args.get("sort_dir", "asc").strip().lower()
    page = parse_positive_int(request.args.get("page"), default=1)
    per_page = current_app.config["DEFAULT_PAGE_SIZE"]

    result = market_service.browse_stocks(
        conn,
        query=query,
        sector=sector,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        per_page=per_page,
    )
    watched_ids = watchlist_repo.get_watched_stock_ids(conn, user_id)

    return render_template(
        "stocks/index.html",
        **result,
        watched_ids=watched_ids,
        filters={"q": query, "sector": sector},
    )


@stocks_bp.route("/<symbol>")
@login_required
def detail(symbol: str):
    conn = get_db()
    user_id = int(g.current_user["id"])
    stock = market_service.get_stock_detail(conn, symbol)
    if stock is None:
        abort(404)

    watch_item = watchlist_repo.get_by_user_and_stock(conn, user_id, int(stock["id"]))
    if watch_item is not None:
        from app.services.watchlist_service import _enrich_item
        watch_item = _enrich_item({**watch_item, **stock, "id": watch_item["id"]})
    user_tx = transaction_repo.list_for_user_stock(conn, user_id, int(stock["id"]))
    holding_ledger = portfolio_service.replay_stock_ledger(user_tx) if user_tx else None
    history_preview = market_service.get_stock_history_series(conn, int(stock["id"]), "6M")

    return render_template(
        "stocks/detail.html",
        stock=stock,
        watch_item=watch_item,
        user_transactions=list(reversed(user_tx)),
        holding_ledger=holding_ledger,
        history_preview=history_preview,
    )
