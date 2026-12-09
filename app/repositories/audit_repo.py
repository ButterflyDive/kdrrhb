# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
"""Audit log repository for security and admin activity tracking."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.db.seed import utc_now_iso


def record(
    conn: sqlite3.Connection,
    *,
    action: str,
    actor_user_id: int | None = None,
    target_type: str | None = None,
    target_id: int | None = None,
    details: str = "",
    ip_address: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (
            actor_user_id, action, target_type, target_id,
            details, ip_address, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            actor_user_id,
            action[:80],
            target_type[:40] if target_type else None,
            target_id,
            details[:500],
            ip_address[:64],
            utc_now_iso(),
        ),
    )
    conn.commit()


def list_logs(
    conn: sqlite3.Connection,
    *,
    action_filter: str = "",
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    clauses: list[str] = []
    params: list[Any] = []

    if action_filter.strip():
        clauses.append("a.action LIKE ?")
        params.append(f"%{action_filter.strip()}%")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    count_row = conn.execute(
        f"SELECT COUNT(*) AS cnt FROM audit_logs a {where_sql}",
        params,
    ).fetchone()
    total = int(count_row["cnt"]) if count_row else 0

    offset = max(0, (page - 1) * per_page)
    rows = conn.execute(
        f"""
        SELECT
            a.id, a.actor_user_id, a.action, a.target_type,
            a.target_id, a.details, a.ip_address, a.created_at,
            u.username AS actor_username
        FROM audit_logs a
        LEFT JOIN users u ON u.id = a.actor_user_id
        {where_sql}
        ORDER BY a.created_at DESC, a.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, per_page, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def list_for_user(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    limit: int = 12,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, actor_user_id, action, target_type, target_id, details, ip_address, created_at
        FROM audit_logs
        WHERE actor_user_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def list_admin_actions(conn: sqlite3.Connection, *, limit: int = 10) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            a.id, a.actor_user_id, a.action, a.target_type,
            a.target_id, a.details, a.ip_address, a.created_at,
            u.username AS actor_username
        FROM audit_logs a
        LEFT JOIN users u ON u.id = a.actor_user_id
        WHERE a.action IN (
            'USER_ACTIVATED', 'USER_DEACTIVATED', 'USER_ROLE_CHANGED',
            'DEMO_PRICES_REFRESHED', 'ADMIN_CREATED_CLI'
        )
        ORDER BY a.created_at DESC, a.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]
