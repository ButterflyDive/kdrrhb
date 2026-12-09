# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""User repository with parameterized SQLite queries."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.db.seed import utc_now_iso

PUBLIC_USER_COLUMNS = """
    id, username, email, full_name, role, is_active,
    currency, bio, last_login_at, created_at, updated_at
"""


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def get_by_id(conn: sqlite3.Connection, user_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        f"SELECT {PUBLIC_USER_COLUMNS} FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    return _row_to_dict(row)


def get_auth_by_id(conn: sqlite3.Connection, user_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    return _row_to_dict(row)


def get_auth_by_identifier(conn: sqlite3.Connection, identifier: str) -> dict[str, Any] | None:
    """Look up a user by email (case-insensitive) or username (case-insensitive)."""
    cleaned = identifier.strip()
    row = conn.execute(
        """
        SELECT * FROM users
        WHERE lower(email) = lower(?) OR lower(username) = lower(?)
        LIMIT 1
        """,
        (cleaned, cleaned),
    ).fetchone()
    return _row_to_dict(row)


def exists_username(conn: sqlite3.Connection, username: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM users WHERE lower(username) = lower(?) LIMIT 1",
        (username,),
    ).fetchone()
    return row is not None


def exists_email(conn: sqlite3.Connection, email: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM users WHERE lower(email) = lower(?) LIMIT 1",
        (email,),
    ).fetchone()
    return row is not None


def create_user(
    conn: sqlite3.Connection,
    *,
    username: str,
    email: str,
    full_name: str,
    password_hash: str,
    role: str = "user",
    currency: str = "INR",
    bio: str = "",
) -> dict[str, Any]:
    now = utc_now_iso()
    cursor = conn.execute(
        """
        INSERT INTO users (
            username, email, full_name, password_hash, role,
            is_active, currency, bio, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
        """,
        (username, email.lower(), full_name, password_hash, role, currency, bio, now, now),
    )
    conn.commit()
    created = get_by_id(conn, int(cursor.lastrowid))
    assert created is not None
    return created


def update_last_login(conn: sqlite3.Connection, user_id: int) -> None:
    now = utc_now_iso()
    conn.execute(
        "UPDATE users SET last_login_at = ?, updated_at = ? WHERE id = ?",
        (now, now, user_id),
    )
    conn.commit()


def update_profile(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    full_name: str,
    bio: str,
    currency: str,
) -> dict[str, Any] | None:
    now = utc_now_iso()
    conn.execute(
        """
        UPDATE users
        SET full_name = ?, bio = ?, currency = ?, updated_at = ?
        WHERE id = ?
        """,
        (full_name, bio, currency, now, user_id),
    )
    conn.commit()
    return get_by_id(conn, user_id)


def update_password_hash(conn: sqlite3.Connection, user_id: int, password_hash: str) -> None:
    now = utc_now_iso()
    conn.execute(
        "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
        (password_hash, now, user_id),
    )
    conn.commit()


def set_active_status(conn: sqlite3.Connection, user_id: int, is_active: bool) -> dict[str, Any] | None:
    now = utc_now_iso()
    conn.execute(
        "UPDATE users SET is_active = ?, updated_at = ? WHERE id = ?",
        (1 if is_active else 0, now, user_id),
    )
    conn.commit()
    return get_by_id(conn, user_id)


def set_role(conn: sqlite3.Connection, user_id: int, role: str) -> dict[str, Any] | None:
    now = utc_now_iso()
    conn.execute(
        "UPDATE users SET role = ?, updated_at = ? WHERE id = ?",
        (role, now, user_id),
    )
    conn.commit()
    return get_by_id(conn, user_id)


def count_active_admins(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM users WHERE role = 'admin' AND is_active = 1"
    ).fetchone()
    return int(row["cnt"]) if row else 0


def list_users(
    conn: sqlite3.Connection,
    *,
    search: str = "",
    role: str = "",
    status: str = "",
    page: int = 1,
    per_page: int = 12,
) -> tuple[list[dict[str, Any]], int]:
    clauses: list[str] = []
    params: list[Any] = []

    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(u.username LIKE ? OR u.email LIKE ? OR u.full_name LIKE ?)")
        params.extend([like, like, like])

    if role in {"user", "admin"}:
        clauses.append("u.role = ?")
        params.append(role)

    if status == "active":
        clauses.append("u.is_active = 1")
    elif status == "inactive":
        clauses.append("u.is_active = 0")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    count_row = conn.execute(
        f"SELECT COUNT(*) AS cnt FROM users u {where_sql}",
        params,
    ).fetchone()
    total = int(count_row["cnt"]) if count_row else 0

    offset = max(0, (page - 1) * per_page)
    rows = conn.execute(
        f"""
        SELECT
            u.id, u.username, u.email, u.full_name, u.role, u.is_active,
            u.currency, u.bio, u.last_login_at, u.created_at, u.updated_at,
            COUNT(t.id) AS transaction_count
        FROM users u
        LEFT JOIN transactions t ON t.user_id = u.id
        {where_sql}
        GROUP BY u.id
        ORDER BY u.created_at DESC, u.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, per_page, offset],
    ).fetchall()
    return [dict(r) for r in rows], total


def get_admin_stats(conn: sqlite3.Connection) -> dict[str, int]:
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS total_users,
            SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) AS active_users,
            SUM(CASE WHEN is_active = 0 THEN 1 ELSE 0 END) AS inactive_users,
            SUM(CASE WHEN role = 'admin' THEN 1 ELSE 0 END) AS admin_users
        FROM users
        """
    ).fetchone()
    return {
        "total_users": int(row["total_users"] or 0),
        "active_users": int(row["active_users"] or 0),
        "inactive_users": int(row["inactive_users"] or 0),
        "admin_users": int(row["admin_users"] or 0),
    }
