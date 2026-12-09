# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Transaction repository with strict user-ownership scoping."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.db.seed import utc_now_iso
from app.utils.validators import normalize_sort

TX_SORT_MAP = {
    "date": "t.tx_date",
    "symbol": "s.symbol",
    "type": "t.tx_type",
    "quantity": "t.quantity",
    "price": "t.price_per_share",
    "total": "(t.quantity * t.price_per_share)",
}


def get_by_id_for_user(
    conn: sqlite3.Connection,
    tx_id: int,
    user_id: int,
) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT
            t.*,
            s.symbol, s.company_name, s.sector, s.current_price, s.is_demo
        FROM transactions t
        JOIN stocks s ON s.id = t.stock_id
        WHERE t.id = ? AND t.user_id = ?
        """,
        (tx_id, user_id),
    ).fetchone()
    return dict(row) if row is not None else None


def list_all_for_user(conn: sqlite3.Connection, user_id: int) -> list[dict[str, Any]]:
    """Return all user transactions ordered chronologically for replay calculations."""
    rows = conn.execute(
        """
        SELECT
            t.*,
            s.symbol, s.company_name, s.sector, s.exchange,
            s.current_price, s.previous_close, s.is_demo
        FROM transactions t
        JOIN stocks s ON s.id = t.stock_id
        WHERE t.user_id = ?
        ORDER BY t.tx_date ASC, t.id ASC
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def list_for_user_stock(
    conn: sqlite3.Connection,
    user_id: int,
    stock_id: int,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT *
        FROM transactions
        WHERE user_id = ? AND stock_id = ?
        ORDER BY tx_date ASC, id ASC
        """,
        (user_id, stock_id),
    ).fetchall()
    return [dict(r) for r in rows]


def list_recent_for_user(
    conn: sqlite3.Connection,
    user_id: int,
    limit: int = 6,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            t.*,
            s.symbol, s.company_name, s.sector, s.current_price
        FROM transactions t
        JOIN stocks s ON s.id = t.stock_id
        WHERE t.user_id = ?
        ORDER BY t.tx_date DESC, t.id DESC
        LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def search_for_user(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    symbol: str = "",
    tx_type: str = "",
    date_from: str = "",
    date_to: str = "",
    sort_by: str = "date",
    sort_dir: str = "desc",
    page: int = 1,
    per_page: int = 12,
) -> tuple[list[dict[str, Any]], int, str, str]:
    clauses: list[str] = ["t.user_id = ?"]
    params: list[Any] = [user_id]

    if symbol.strip():
        like = f"%{symbol.strip()}%"
        clauses.append("(s.symbol LIKE ? OR s.company_name LIKE ?)")
        params.extend([like, like])

    if tx_type.strip().upper() in {"BUY", "SELL"}:
        clauses.append("t.tx_type = ?")
        params.append(tx_type.strip().upper())

    if date_from.strip():
        clauses.append("t.tx_date >= ?")
        params.append(date_from.strip())

    if date_to.strip():
        clauses.append("t.tx_date <= ?")
        params.append(date_to.strip())

    where_sql = f"WHERE {' AND '.join(clauses)}"
    safe_key, safe_dir, order_expr = normalize_sort(
        sort_by, sort_dir, TX_SORT_MAP, default_key="date", default_dir="desc"
    )
    sql_dir = "ASC" if safe_dir == "asc" else "DESC"

    count_row = conn.execute(
        f"""
        SELECT COUNT(*) AS cnt
        FROM transactions t
        JOIN stocks s ON s.id = t.stock_id
        {where_sql}
        """,
        params,
    ).fetchone()
    total = int(count_row["cnt"]) if count_row else 0

    offset = max(0, (page - 1) * per_page)
    rows = conn.execute(
        f"""
        SELECT
            t.*,
            s.symbol, s.company_name, s.sector, s.current_price, s.is_demo
        FROM transactions t
        JOIN stocks s ON s.id = t.stock_id
        {where_sql}
        ORDER BY {order_expr} {sql_dir}, t.id {sql_dir}
        LIMIT ? OFFSET ?
        """,
        [*params, per_page, offset],
    ).fetchall()
    return [dict(r) for r in rows], total, safe_key, safe_dir


def create_transaction(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    stock_id: int,
    tx_type: str,
    quantity: float,
    price_per_share: float,
    fees: float,
    tx_date: str,
    notes: str,
) -> dict[str, Any]:
    now = utc_now_iso()
    cursor = conn.execute(
        """
        INSERT INTO transactions (
            user_id, stock_id, tx_type, quantity, price_per_share,
            fees, tx_date, notes, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, stock_id, tx_type, quantity, price_per_share, fees, tx_date, notes, now, now),
    )
    conn.commit()
    created = get_by_id_for_user(conn, int(cursor.lastrowid), user_id)
    assert created is not None
    return created


def update_transaction(
    conn: sqlite3.Connection,
    tx_id: int,
    user_id: int,
    *,
    stock_id: int,
    tx_type: str,
    quantity: float,
    price_per_share: float,
    fees: float,
    tx_date: str,
    notes: str,
) -> dict[str, Any] | None:
    now = utc_now_iso()
    cursor = conn.execute(
        """
        UPDATE transactions
        SET stock_id = ?, tx_type = ?, quantity = ?, price_per_share = ?,
            fees = ?, tx_date = ?, notes = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (stock_id, tx_type, quantity, price_per_share, fees, tx_date, notes, now, tx_id, user_id),
    )
    conn.commit()
    if cursor.rowcount == 0:
        return None
    return get_by_id_for_user(conn, tx_id, user_id)


def delete_transaction(conn: sqlite3.Connection, tx_id: int, user_id: int) -> bool:
    cursor = conn.execute(
        "DELETE FROM transactions WHERE id = ? AND user_id = ?",
        (tx_id, user_id),
    )
    conn.commit()
    return cursor.rowcount > 0


def get_admin_transaction_stats(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS total_transactions,
            SUM(CASE WHEN tx_type = 'BUY' THEN 1 ELSE 0 END) AS buy_count,
            SUM(CASE WHEN tx_type = 'SELL' THEN 1 ELSE 0 END) AS sell_count,
            COALESCE(SUM(quantity * price_per_share), 0) AS total_volume
        FROM transactions
        """
    ).fetchone()
    top_stocks = conn.execute(
        """
        SELECT s.symbol, s.company_name, COUNT(t.id) AS tx_count
        FROM transactions t
        JOIN stocks s ON s.id = t.stock_id
        GROUP BY s.id
        ORDER BY tx_count DESC, s.symbol ASC
        LIMIT 5
        """
    ).fetchall()
    return {
        "total_transactions": int(row["total_transactions"] or 0),
        "buy_count": int(row["buy_count"] or 0),
        "sell_count": int(row["sell_count"] or 0),
        "total_volume": float(row["total_volume"] or 0),
        "top_stocks": [dict(r) for r in top_stocks],
    }
