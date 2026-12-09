# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Transaction CRUD service with full chronological integrity validation."""

from __future__ import annotations

import csv
import io
import sqlite3
from decimal import Decimal
from typing import Any

from app.repositories import audit_repo, stock_repo, transaction_repo
from app.services import notification_service
from app.services.portfolio_service import replay_stock_ledger
from app.utils.validators import (
    ValidationError,
    validate_decimal,
    validate_iso_date,
    validate_notes,
    validate_symbol,
    validate_tx_type,
)

MAX_QUANTITY = Decimal("10000000")
MAX_PRICE = Decimal("10000000")
MAX_FEES = Decimal("1000000")


def _validate_payload(
    conn: sqlite3.Connection,
    *,
    symbol: str,
    tx_type: str,
    quantity: str | float | Decimal,
    price_per_share: str | float | Decimal,
    fees: str | float | Decimal | None,
    tx_date: str,
    notes: str | None,
) -> dict[str, Any]:
    clean_symbol = validate_symbol(symbol)
    stock = stock_repo.get_by_symbol(conn, clean_symbol)
    if stock is None:
        raise ValidationError("symbol", f"Stock symbol '{clean_symbol}' was not found in the demo catalog.")

    clean_type = validate_tx_type(tx_type)
    clean_qty = validate_decimal(
        quantity,
        field="quantity",
        label="Quantity",
        strictly_positive=True,
        max_value=MAX_QUANTITY,
        places=4,
    )
    clean_price = validate_decimal(
        price_per_share,
        field="price_per_share",
        label="Price per share",
        strictly_positive=True,
        max_value=MAX_PRICE,
        places=2,
    )
    raw_fees = "0" if fees is None or str(fees).strip() == "" else fees
    clean_fees = validate_decimal(
        raw_fees,
        field="fees",
        label="Brokerage / fees",
        min_value=Decimal("0"),
        max_value=MAX_FEES,
        places=2,
    )
    clean_date = validate_iso_date(tx_date, field="tx_date", label="Transaction date", allow_future=False)
    clean_notes = validate_notes(notes, max_len=300, field="notes")

    return {
        "stock": stock,
        "tx_type": clean_type,
        "quantity": clean_qty,
        "price_per_share": clean_price,
        "fees": clean_fees,
        "tx_date": clean_date,
        "notes": clean_notes,
    }


def _assert_valid_ledger(
    conn: sqlite3.Connection,
    user_id: int,
    stock_id: int,
    *,
    replace_tx_id: int | None = None,
    remove_tx_id: int | None = None,
    candidate_tx: dict[str, Any] | None = None,
) -> None:
    """Simulate the full chronological ledger for (user, stock) before persisting."""
    rows = transaction_repo.list_for_user_stock(conn, user_id, stock_id)
    simulated: list[dict[str, Any]] = []
    for row in rows:
        rid = int(row["id"])
        if remove_tx_id is not None and rid == remove_tx_id:
            continue
        if replace_tx_id is not None and rid == replace_tx_id:
            continue
        simulated.append(row)

    if candidate_tx is not None:
        simulated.append(candidate_tx)

    simulated.sort(key=lambda t: (str(t["tx_date"]), int(t.get("id", 999_999_999))))
    try:
        replay_stock_ledger(simulated)
    except ValueError as exc:
        raise ValidationError("quantity", str(exc)) from exc


def add_transaction(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    symbol: str,
    tx_type: str,
    quantity: str | float | Decimal,
    price_per_share: str | float | Decimal,
    fees: str | float | Decimal | None = "0",
    tx_date: str,
    notes: str | None = "",
    ip_address: str = "",
) -> dict[str, Any]:
    data = _validate_payload(
        conn,
        symbol=symbol,
        tx_type=tx_type,
        quantity=quantity,
        price_per_share=price_per_share,
        fees=fees,
        tx_date=tx_date,
        notes=notes,
    )
    stock = data["stock"]
    candidate = {
        "id": 999_999_999,
        "tx_type": data["tx_type"],
        "quantity": data["quantity"],
        "price_per_share": data["price_per_share"],
        "fees": data["fees"],
        "tx_date": data["tx_date"],
    }
    _assert_valid_ledger(conn, user_id, int(stock["id"]), candidate_tx=candidate)

    created = transaction_repo.create_transaction(
        conn,
        user_id=user_id,
        stock_id=int(stock["id"]),
        tx_type=data["tx_type"],
        quantity=float(data["quantity"]),
        price_per_share=float(data["price_per_share"]),
        fees=float(data["fees"]),
        tx_date=data["tx_date"],
        notes=data["notes"],
    )
    audit_repo.record(
        conn,
        action="TX_CREATED",
        actor_user_id=user_id,
        target_type="transaction",
        target_id=int(created["id"]),
        details=f"{data['tx_type']} {data['quantity']} {stock['symbol']} @ {data['price_per_share']}",
        ip_address=ip_address,
    )
    notification_service.notify(
        conn,
        user_id=user_id,
        category="trade",
        title=f"{data['tx_type']} order recorded: {stock['symbol']}",
        message=f"Recorded {data['tx_type']} of {data['quantity']} {stock['symbol']} at ₹{data['price_per_share']:,.2f} on {data['tx_date']}.",
        link_url=f"/transactions/{int(created['id'])}",
    )
    return created


def edit_transaction(
    conn: sqlite3.Connection,
    tx_id: int,
    user_id: int,
    *,
    symbol: str,
    tx_type: str,
    quantity: str | float | Decimal,
    price_per_share: str | float | Decimal,
    fees: str | float | Decimal | None = "0",
    tx_date: str,
    notes: str | None = "",
    ip_address: str = "",
) -> dict[str, Any]:
    existing = transaction_repo.get_by_id_for_user(conn, tx_id, user_id)
    if existing is None:
        raise LookupError("Transaction not found.")

    data = _validate_payload(
        conn,
        symbol=symbol,
        tx_type=tx_type,
        quantity=quantity,
        price_per_share=price_per_share,
        fees=fees,
        tx_date=tx_date,
        notes=notes,
    )
    old_stock_id = int(existing["stock_id"])
    new_stock_id = int(data["stock"]["id"])

    # If the stock changed, removing the transaction from the old stock must leave it valid.
    if old_stock_id != new_stock_id:
        _assert_valid_ledger(conn, user_id, old_stock_id, remove_tx_id=tx_id)

    candidate = {
        "id": tx_id,
        "tx_type": data["tx_type"],
        "quantity": data["quantity"],
        "price_per_share": data["price_per_share"],
        "fees": data["fees"],
        "tx_date": data["tx_date"],
    }
    _assert_valid_ledger(
        conn,
        user_id,
        new_stock_id,
        replace_tx_id=tx_id if old_stock_id == new_stock_id else None,
        candidate_tx=candidate,
    )

    updated = transaction_repo.update_transaction(
        conn,
        tx_id,
        user_id,
        stock_id=new_stock_id,
        tx_type=data["tx_type"],
        quantity=float(data["quantity"]),
        price_per_share=float(data["price_per_share"]),
        fees=float(data["fees"]),
        tx_date=data["tx_date"],
        notes=data["notes"],
    )
    if updated is None:
        raise LookupError("Transaction not found.")

    audit_repo.record(
        conn,
        action="TX_UPDATED",
        actor_user_id=user_id,
        target_type="transaction",
        target_id=tx_id,
        details=f"Updated #{tx_id}: {data['tx_type']} {data['quantity']} {data['stock']['symbol']} @ {data['price_per_share']}",
        ip_address=ip_address,
    )
    return updated


def remove_transaction(
    conn: sqlite3.Connection,
    tx_id: int,
    user_id: int,
    *,
    ip_address: str = "",
) -> None:
    existing = transaction_repo.get_by_id_for_user(conn, tx_id, user_id)
    if existing is None:
        raise LookupError("Transaction not found.")

    _assert_valid_ledger(conn, user_id, int(existing["stock_id"]), remove_tx_id=tx_id)
    deleted = transaction_repo.delete_transaction(conn, tx_id, user_id)
    if not deleted:
        raise LookupError("Transaction not found.")

    audit_repo.record(
        conn,
        action="TX_DELETED",
        actor_user_id=user_id,
        target_type="transaction",
        target_id=tx_id,
        details=f"Deleted {existing['tx_type']} {existing['quantity']} {existing['symbol']} on {existing['tx_date']}",
        ip_address=ip_address,
    )


def export_transactions_csv(conn: sqlite3.Connection, user_id: int) -> str:
    rows = transaction_repo.list_all_for_user(conn, user_id)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Date",
            "Symbol",
            "Company",
            "Type",
            "Quantity",
            "Price Per Share",
            "Fees",
            "Total Amount",
            "Notes",
            "Disclaimer",
        ]
    )
    for r in rows:
        qty = Decimal(str(r["quantity"]))
        price = Decimal(str(r["price_per_share"]))
        fees = Decimal(str(r["fees"]))
        total = qty * price + fees if r["tx_type"] == "BUY" else qty * price - fees
        writer.writerow(
            [
                r["tx_date"],
                r["symbol"],
                r["company_name"],
                r["tx_type"],
                str(qty),
                str(price),
                str(fees),
                str(total.quantize(Decimal("0.01"))),
                r["notes"],
                "Demo Data — Not Live Market Prices.",
            ]
        )
    return output.getvalue()
