# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Database-backed notification repository scoped strictly per user."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.db.seed import utc_now_iso


def create_notification(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    category: str,
    title: str,
    message: str,
    link_url: str = "",
) -> dict[str, Any]:
    now = utc_now_iso()
    cursor = conn.execute(
        """
        INSERT INTO notifications (user_id, category, title, message, link_url, is_read, created_at)
        VALUES (?, ?, ?, ?, ?, 0, ?)
        """,
        (user_id, category, title[:120], message[:400], link_url[:200], now),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM notifications WHERE id = ?", (int(cursor.lastrowid),)).fetchone()
    assert row is not None
    return dict(row)


def count_unread(conn: sqlite3.Connection, user_id: int) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
        (user_id,),
    ).fetchone()
    return int(row["cnt"]) if row else 0


def list_recent(conn: sqlite3.Connection, user_id: int, limit: int = 8) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, user_id, category, title, message, link_url, is_read, created_at
        FROM notifications
        WHERE user_id = ?
        ORDER BY is_read ASC, created_at DESC, id DESC
        LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def list_paginated(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    category: str = "",
    status: str = "",
    page: int = 1,
    per_page: int = 15,
) -> tuple[list[dict[str, Any]], int]:
    clauses = ["user_id = ?"]
    params: list[Any] = [user_id]

    if category in {"trade", "watchlist", "security", "profile", "admin", "system", "info"}:
        clauses.append("category = ?")
        params.append(category)

    if status == "unread":
        clauses.append("is_read = 0")
    elif status == "read":
        clauses.append("is_read = 1")

    where_sql = f"WHERE {' AND '.join(clauses)}"
    count_row = conn.execute(
        f"SELECT COUNT(*) AS cnt FROM notifications {where_sql}",
        params,
    ).fetchone()
    total = int(count_row["cnt"]) if count_row else 0

    offset = max(0, (page - 1) * per_page)
    rows = conn.execute(
        f"""
        SELECT id, user_id, category, title, message, link_url, is_read, created_at
        FROM notifications
        {where_sql}
        ORDER BY created_at DESC, id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, per_page, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def mark_read(conn: sqlite3.Connection, notification_id: int, user_id: int) -> bool:
    cursor = conn.execute(
        "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
        (notification_id, user_id),
    )
    conn.commit()
    return cursor.rowcount > 0


def mark_all_read(conn: sqlite3.Connection, user_id: int) -> int:
    cursor = conn.execute(
        "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0",
        (user_id,),
    )
    conn.commit()
    return cursor.rowcount


def delete_notification(conn: sqlite3.Connection, notification_id: int, user_id: int) -> bool:
    cursor = conn.execute(
        "DELETE FROM notifications WHERE id = ? AND user_id = ?",
        (notification_id, user_id),
    )
    conn.commit()
    return cursor.rowcount > 0


def has_recent_alert(
    conn: sqlite3.Connection,
    user_id: int,
    title: str,
    message: str,
) -> bool:
    """Prevent spamming identical unread watchlist alerts on repeated refreshes."""
    row = conn.execute(
        """
        SELECT 1 FROM notifications
        WHERE user_id = ? AND title = ? AND message = ? AND is_read = 0
        LIMIT 1
        """,
        (user_id, title[:120], message[:400]),
    ).fetchone()
    return row is not None
