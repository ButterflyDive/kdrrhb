# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Notification service with real event triggers and watchlist alert checks."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.repositories import notification_repo


def notify(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    category: str,
    title: str,
    message: str,
    link_url: str = "",
) -> dict[str, Any]:
    return notification_repo.create_notification(
        conn,
        user_id=user_id,
        category=category,
        title=title,
        message=message,
        link_url=link_url,
    )


def check_and_notify_watchlist_targets(
    conn: sqlite3.Connection,
    *,
    user_id: int | None = None,
) -> int:
    """Emit real DB notifications for watchlist items whose demo price reached target."""
    if user_id is not None:
        rows = conn.execute(
            """
            SELECT w.user_id, w.target_price, s.symbol, s.current_price
            FROM watchlist w
            JOIN stocks s ON s.id = w.stock_id
            WHERE w.user_id = ? AND w.target_price IS NOT NULL AND s.current_price >= w.target_price
            """,
            (user_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT w.user_id, w.target_price, s.symbol, s.current_price
            FROM watchlist w
            JOIN stocks s ON s.id = w.stock_id
            JOIN users u ON u.id = w.user_id
            WHERE u.is_active = 1 AND w.target_price IS NOT NULL AND s.current_price >= w.target_price
            """
        ).fetchall()

    created = 0
    for r in rows:
        uid = int(r["user_id"])
        sym = str(r["symbol"])
        curr = float(r["current_price"])
        target = float(r["target_price"])
        title = f"Watchlist target reached: {sym}"
        message = (
            f"{sym} simulated demo price (₹{curr:,.2f}) reached or exceeded your target "
            f"(₹{target:,.2f}). Demo Data — Not Live Market Prices."
        )
        if not notification_repo.has_recent_alert(conn, uid, title, message):
            notification_repo.create_notification(
                conn,
                user_id=uid,
                category="watchlist",
                title=title,
                message=message,
                link_url="/watchlist/",
            )
            created += 1
    return created


def get_header_snapshot(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    return {
        "unread_count": notification_repo.count_unread(conn, user_id),
        "recent": notification_repo.list_recent(conn, user_id, limit=6),
    }
