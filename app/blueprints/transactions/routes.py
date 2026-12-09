# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Transactions blueprint: list, filter, sort, paginate, CRUD, CSV export."""

from __future__ import annotations

from datetime import date

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from app.db.connection import get_db
from app.repositories import stock_repo, transaction_repo
from app.services import portfolio_service, transaction_service
from app.utils.decorators import login_required
from app.utils.validators import ValidationError, parse_positive_int

transactions_bp = Blueprint("transactions", __name__, url_prefix="/transactions")


@transactions_bp.route("/")
@login_required
def index():
    conn = get_db()
    user_id = int(g.current_user["id"])

    symbol_filter = request.args.get("symbol", "").strip()
    type_filter = request.args.get("tx_type", "").strip().upper()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()
    sort_by = request.args.get("sort_by", "date").strip().lower()
    sort_dir = request.args.get("sort_dir", "desc").strip().lower()
    page = parse_positive_int(request.args.get("page"), default=1)
    per_page = current_app.config["DEFAULT_PAGE_SIZE"]

    rows, total, safe_sort, safe_dir = transaction_repo.search_for_user(
        conn,
        user_id,
        symbol=symbol_filter,
        tx_type=type_filter,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        per_page=per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    summary = portfolio_service.get_user_portfolio(conn, user_id)

    return render_template(
        "transactions/index.html",
        transactions=rows,
        total=total,
        page=page,
        total_pages=total_pages,
        sort_by=safe_sort,
        sort_dir=safe_dir,
        filters={
            "symbol": symbol_filter,
            "tx_type": type_filter,
            "date_from": date_from,
            "date_to": date_to,
        },
        kpis=summary["kpis"],
    )


@transactions_bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    conn = get_db()
    user_id = int(g.current_user["id"])
    stocks = stock_repo.list_all_basic(conn)
    preselected_symbol = request.args.get("symbol", "").strip().upper()
    preselected_type = request.args.get("type", "BUY").strip().upper()
    if preselected_type not in {"BUY", "SELL"}:
        preselected_type = "BUY"

    default_price = ""
    if preselected_symbol:
        matched = next((s for s in stocks if s["symbol"] == preselected_symbol), None)
        if matched:
            default_price = f"{float(matched['current_price']):.2f}"

    form_data = {
        "symbol": preselected_symbol,
        "tx_type": preselected_type,
        "quantity": "",
        "price_per_share": default_price,
        "fees": "0",
        "tx_date": date.today().isoformat(),
        "notes": "",
    }
    errors: dict[str, str] = {}

    if request.method == "POST":
        form_data = {
            "symbol": request.form.get("symbol", "").strip().upper(),
            "tx_type": request.form.get("tx_type", "BUY").strip().upper(),
            "quantity": request.form.get("quantity", "").strip(),
            "price_per_share": request.form.get("price_per_share", "").strip(),
            "fees": request.form.get("fees", "0").strip(),
            "tx_date": request.form.get("tx_date", "").strip(),
            "notes": request.form.get("notes", "").strip(),
        }
        try:
            created = transaction_service.add_transaction(
                conn,
                user_id,
                symbol=form_data["symbol"],
                tx_type=form_data["tx_type"],
                quantity=form_data["quantity"],
                price_per_share=form_data["price_per_share"],
                fees=form_data["fees"],
                tx_date=form_data["tx_date"],
                notes=form_data["notes"],
                ip_address=request.remote_addr or "",
            )
            flash(
                f"Recorded {created['tx_type']} transaction for {created['symbol']}.",
                "success",
            )
            return redirect(url_for("transactions.index"))
        except ValidationError as exc:
            errors[exc.field] = exc.message
            flash(exc.message, "error")

    return render_template(
        "transactions/form.html",
        mode="add",
        tx_id=None,
        form_data=form_data,
        errors=errors,
        stocks=stocks,
        today=date.today().isoformat(),
    )


@transactions_bp.route("/<int:tx_id>")
@login_required
def detail(tx_id: int):
    conn = get_db()
    user_id = int(g.current_user["id"])
    tx = transaction_repo.get_by_id_for_user(conn, tx_id, user_id)
    if tx is None:
        abort(404)

    stock_txs = transaction_repo.list_for_user_stock(conn, user_id, int(tx["stock_id"]))
    ledger = portfolio_service.replay_stock_ledger(stock_txs)
    from decimal import Decimal
    qty = Decimal(str(tx["quantity"]))
    price = Decimal(str(tx["price_per_share"]))
    fees = Decimal(str(tx["fees"]))
    gross = qty * price
    net_total = (gross + fees) if tx["tx_type"] == "BUY" else (gross - fees)
    curr_price = Decimal(str(tx["current_price"]))
    lot_market_value = qty * curr_price
    lot_delta = (lot_market_value - gross) if tx["tx_type"] == "BUY" else (gross - lot_market_value)

    return render_template(
        "transactions/detail.html",
        tx=tx,
        gross=gross,
        net_total=net_total,
        lot_market_value=lot_market_value,
        lot_delta=lot_delta,
        ledger=ledger,
    )


@transactions_bp.route("/<int:tx_id>/edit", methods=["GET", "POST"])
@login_required
def edit(tx_id: int):
    conn = get_db()
    user_id = int(g.current_user["id"])
    existing = transaction_repo.get_by_id_for_user(conn, tx_id, user_id)
    if existing is None:
        abort(404)

    stocks = stock_repo.list_all_basic(conn)
    form_data = {
        "symbol": str(existing["symbol"]),
        "tx_type": str(existing["tx_type"]),
        "quantity": str(existing["quantity"]),
        "price_per_share": f"{float(existing['price_per_share']):.2f}",
        "fees": f"{float(existing['fees']):.2f}",
        "tx_date": str(existing["tx_date"]),
        "notes": str(existing["notes"]),
    }
    errors: dict[str, str] = {}

    if request.method == "POST":
        form_data = {
            "symbol": request.form.get("symbol", "").strip().upper(),
            "tx_type": request.form.get("tx_type", "BUY").strip().upper(),
            "quantity": request.form.get("quantity", "").strip(),
            "price_per_share": request.form.get("price_per_share", "").strip(),
            "fees": request.form.get("fees", "0").strip(),
            "tx_date": request.form.get("tx_date", "").strip(),
            "notes": request.form.get("notes", "").strip(),
        }
        try:
            updated = transaction_service.edit_transaction(
                conn,
                tx_id,
                user_id,
                symbol=form_data["symbol"],
                tx_type=form_data["tx_type"],
                quantity=form_data["quantity"],
                price_per_share=form_data["price_per_share"],
                fees=form_data["fees"],
                tx_date=form_data["tx_date"],
                notes=form_data["notes"],
                ip_address=request.remote_addr or "",
            )
            flash(f"Updated transaction for {updated['symbol']}.", "success")
            return redirect(url_for("transactions.index"))
        except ValidationError as exc:
            errors[exc.field] = exc.message
            flash(exc.message, "error")
        except LookupError:
            abort(404)

    return render_template(
        "transactions/form.html",
        mode="edit",
        tx_id=tx_id,
        form_data=form_data,
        errors=errors,
        stocks=stocks,
        today=date.today().isoformat(),
    )


@transactions_bp.route("/<int:tx_id>/delete", methods=["POST"])
@login_required
def delete(tx_id: int):
    conn = get_db()
    user_id = int(g.current_user["id"])
    try:
        transaction_service.remove_transaction(
            conn,
            tx_id,
            user_id,
            ip_address=request.remote_addr or "",
        )
        flash("Transaction deleted and portfolio recalculated.", "success")
    except LookupError:
        abort(404)
    except ValidationError as exc:
        flash(exc.message, "error")
    return redirect(url_for("transactions.index"))


@transactions_bp.route("/export")
@login_required
def export_csv():
    csv_data = transaction_service.export_transactions_csv(get_db(), int(g.current_user["id"]))
    return Response(
        csv_data,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="portfolio_transactions_demo.csv"'
        },
    )
