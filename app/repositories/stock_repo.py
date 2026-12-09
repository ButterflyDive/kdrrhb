# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Stock and price history repository."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.utils.validators import normalize_sort

STOCK_SORT_MAP = {
    "symbol": "symbol",
    "company": "company_name",
    "sector": "sector",
    "price": "current_price",
    "change": "(current_price - previous_close) / previous_close",
    "market_cap": "market_cap_cr",
}


def get_by_id(conn: sqlite3.Connection, stock_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM stocks WHERE id = ?", (stock_id,)).fetchone()
    return dict(row) if row is not None else None


def get_by_symbol(conn: sqlite3.Connection, symbol: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM stocks WHERE upper(symbol) = upper(?)",
        (symbol.strip(),),
    ).fetchone()
    return dict(row) if row is not None else None


def list_all_basic(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, symbol, company_name, sector, current_price, previous_close, is_demo
        FROM stocks
        ORDER BY symbol ASC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def list_sectors(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT DISTINCT sector FROM stocks ORDER BY sector ASC").fetchall()
    return [str(r["sector"]) for r in rows]


def search_stocks(
    conn: sqlite3.Connection,
    *,
    query: str = "",
    sector: str = "",
    sort_by: str = "symbol",
    sort_dir: str = "asc",
    page: int = 1,
    per_page: int = 12,
) -> tuple[list[dict[str, Any]], int, str, str]:
    clauses: list[str] = []
    params: list[Any] = []

    if query.strip():
        like = f"%{query.strip()}%"
        clauses.append("(symbol LIKE ? OR company_name LIKE ? OR sector LIKE ?)")
        params.extend([like, like, like])

    if sector.strip():
        clauses.append("sector = ?")
        params.append(sector.strip())

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    safe_key, safe_dir, order_expr = normalize_sort(
        sort_by, sort_dir, STOCK_SORT_MAP, default_key="symbol", default_dir="asc"
    )
    sql_dir = "ASC" if safe_dir == "asc" else "DESC"

    count_row = conn.execute(f"SELECT COUNT(*) AS cnt FROM stocks {where_sql}", params).fetchone()
    total = int(count_row["cnt"]) if count_row else 0

    offset = max(0, (page - 1) * per_page)
    rows = conn.execute(
        f"""
        SELECT *
        FROM stocks
        {where_sql}
        ORDER BY {order_expr} {sql_dir}, symbol ASC
        LIMIT ? OFFSET ?
        """,
        [*params, per_page, offset],
    ).fetchall()
    return [dict(r) for r in rows], total, safe_key, safe_dir


def get_price_history(
    conn: sqlite3.Connection,
    stock_id: int,
    *,
    since_date: str | None = None,
) -> list[dict[str, Any]]:
    if since_date:
        rows = conn.execute(
            """
            SELECT price_date, close_price
            FROM stock_price_history
            WHERE stock_id = ? AND price_date >= ?
            ORDER BY price_date ASC
            """,
            (stock_id, since_date),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT price_date, close_price
            FROM stock_price_history
            WHERE stock_id = ?
            ORDER BY price_date ASC
            """,
            (stock_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_history_for_stocks(
    conn: sqlite3.Connection,
    stock_ids: list[int],
    *,
    since_date: str | None = None,
) -> list[dict[str, Any]]:
    if not stock_ids:
        return []
    placeholders = ",".join("?" for _ in stock_ids)
    params: list[Any] = list(stock_ids)
    date_clause = ""
    if since_date:
        date_clause = "AND price_date >= ?"
        params.append(since_date)

    rows = conn.execute(
        f"""
        SELECT stock_id, price_date, close_price
        FROM stock_price_history
        WHERE stock_id IN ({placeholders}) {date_clause}
        ORDER BY price_date ASC, stock_id ASC
        """,
        params,
    ).fetchall()
    return [dict(r) for r in rows]


def count_stocks(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) AS cnt FROM stocks").fetchone()
    return int(row["cnt"]) if row else 0


def get_latest_price_update(conn: sqlite3.Connection) -> str | None:
    row = conn.execute("SELECT MAX(price_updated_at) AS latest FROM stocks").fetchone()
    return str(row["latest"]) if row and row["latest"] else None
