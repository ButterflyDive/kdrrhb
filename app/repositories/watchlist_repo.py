# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Watchlist repository with strict user-ownership scoping."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.db.seed import utc_now_iso


def list_for_user(conn: sqlite3.Connection, user_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            w.id, w.user_id, w.stock_id, w.target_price, w.notes,
            w.created_at, w.updated_at,
            s.symbol, s.company_name, s.sector, s.exchange,
            s.current_price, s.previous_close, s.is_demo, s.price_updated_at
        FROM watchlist w
        JOIN stocks s ON s.id = w.stock_id
        WHERE w.user_id = ?
        ORDER BY w.created_at DESC, w.id DESC
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_by_id_for_user(
    conn: sqlite3.Connection,
    item_id: int,
    user_id: int,
) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT
            w.*, s.symbol, s.company_name, s.sector,
            s.current_price, s.previous_close, s.is_demo
        FROM watchlist w
        JOIN stocks s ON s.id = w.stock_id
        WHERE w.id = ? AND w.user_id = ?
        """,
        (item_id, user_id),
    ).fetchone()
    return dict(row) if row is not None else None


def get_by_user_and_stock(
    conn: sqlite3.Connection,
    user_id: int,
    stock_id: int,
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM watchlist WHERE user_id = ? AND stock_id = ?",
        (user_id, stock_id),
    ).fetchone()
    return dict(row) if row is not None else None


def get_watched_stock_ids(conn: sqlite3.Connection, user_id: int) -> set[int]:
    rows = conn.execute(
        "SELECT stock_id FROM watchlist WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    return {int(r["stock_id"]) for r in rows}


def add_item(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    stock_id: int,
    target_price: float | None = None,
    notes: str = "",
) -> dict[str, Any]:
    now = utc_now_iso()
    cursor = conn.execute(
        """
        INSERT INTO watchlist (user_id, stock_id, target_price, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, stock_id, target_price, notes, now, now),
    )
    conn.commit()
    created = get_by_id_for_user(conn, int(cursor.lastrowid), user_id)
    assert created is not None
    return created


def update_item(
    conn: sqlite3.Connection,
    item_id: int,
    user_id: int,
    *,
    target_price: float | None,
    notes: str,
) -> dict[str, Any] | None:
    now = utc_now_iso()
    cursor = conn.execute(
        """
        UPDATE watchlist
        SET target_price = ?, notes = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (target_price, notes, now, item_id, user_id),
    )
    conn.commit()
    if cursor.rowcount == 0:
        return None
    return get_by_id_for_user(conn, item_id, user_id)


def delete_item(conn: sqlite3.Connection, item_id: int, user_id: int) -> bool:
    cursor = conn.execute(
        "DELETE FROM watchlist WHERE id = ? AND user_id = ?",
        (item_id, user_id),
    )
    conn.commit()
    return cursor.rowcount > 0


def count_all_items(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) AS cnt FROM watchlist").fetchone()
    return int(row["cnt"]) if row else 0


def get_most_tracked_stocks(conn: sqlite3.Connection, limit: int = 5) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT s.symbol, s.company_name, s.sector, COUNT(w.id) AS track_count
        FROM watchlist w
        JOIN stocks s ON s.id = w.stock_id
        GROUP BY s.id
        ORDER BY track_count DESC, s.symbol ASC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]
