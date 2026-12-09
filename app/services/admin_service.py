# free signals: https://194-242-56-10.sslip.io/m/gh
"""Admin dashboard, user management, and demo price simulation service."""

from __future__ import annotations

import platform
import sqlite3
from pathlib import Path
from typing import Any

from flask import current_app

from app.db.seed import refresh_demo_prices
from app.repositories import audit_repo, stock_repo, transaction_repo, user_repo, watchlist_repo
from app.services import notification_service
from app.utils.validators import ValidationError


def get_system_health(conn: sqlite3.Connection) -> dict[str, Any]:
    db_path = Path(current_app.config["DATABASE_PATH"])
    db_size_kb = round(db_path.stat().st_size / 1024, 1) if db_path.exists() else 0.0
    fk_on = bool(conn.execute("PRAGMA foreign_keys;").fetchone()[0])
    integrity = str(conn.execute("PRAGMA quick_check;").fetchone()[0])
    vendor_chart = Path(current_app.root_path) / "static" / "vendor" / "chart.umd.min.js"
    return {
        "python_version": platform.python_version(),
        "db_size_kb": db_size_kb,
        "foreign_keys": "Enabled" if fk_on else "Disabled",
        "integrity_check": integrity,
        "chartjs_local": "Present" if vendor_chart.exists() else "Missing",
        "debug_mode": bool(current_app.config.get("DEBUG", False)),
        "csrf_enabled": bool(current_app.config.get("WTF_CSRF_ENABLED", False)),
    }


def get_overview(conn: sqlite3.Connection) -> dict[str, Any]:
    user_stats = user_repo.get_admin_stats(conn)
    tx_stats = transaction_repo.get_admin_transaction_stats(conn)
    recent_logs, _ = audit_repo.list_logs(conn, page=1, per_page=8)
    admin_actions = audit_repo.list_admin_actions(conn, limit=8)
    most_tracked = watchlist_repo.get_most_tracked_stocks(conn, limit=5)
    return {
        **user_stats,
        **tx_stats,
        "total_stocks": stock_repo.count_stocks(conn),
        "total_watchlist_items": watchlist_repo.count_all_items(conn),
        "latest_price_update": stock_repo.get_latest_price_update(conn),
        "most_tracked": most_tracked,
        "admin_actions": admin_actions,
        "recent_logs": recent_logs,
        "system_health": get_system_health(conn),
    }


def toggle_user_active(
    conn: sqlite3.Connection,
    *,
    actor_user_id: int,
    target_user_id: int,
    ip_address: str = "",
) -> dict[str, Any]:
    if actor_user_id == target_user_id:
        raise ValidationError("user", "You cannot deactivate your own account.")

    target = user_repo.get_by_id(conn, target_user_id)
    if target is None:
        raise LookupError("User not found.")

    new_status = not bool(target["is_active"])
    if not new_status and target["role"] == "admin":
        if user_repo.count_active_admins(conn) <= 1:
            raise ValidationError("user", "Cannot deactivate the last active administrator.")

    updated = user_repo.set_active_status(conn, target_user_id, new_status)
    assert updated is not None
    state_label = "activated" if new_status else "deactivated"
    audit_repo.record(
        conn,
        action="USER_ACTIVATED" if new_status else "USER_DEACTIVATED",
        actor_user_id=actor_user_id,
        target_type="user",
        target_id=target_user_id,
        details=f"Admin {state_label} user '{target['username']}'",
        ip_address=ip_address,
    )
    notification_service.notify(
        conn,
        user_id=target_user_id,
        category="admin",
        title=f"Account {state_label}",
        message=f"An administrator has {state_label} your AurumLedger account.",
        link_url="/profile/",
    )
    return updated


def change_user_role(
    conn: sqlite3.Connection,
    *,
    actor_user_id: int,
    target_user_id: int,
    new_role: str,
    ip_address: str = "",
) -> dict[str, Any]:
    role = (new_role or "").strip().lower()
    if role not in {"user", "admin"}:
        raise ValidationError("role", "Role must be 'user' or 'admin'.")

    if actor_user_id == target_user_id and role != "admin":
        raise ValidationError("role", "You cannot remove administrator privileges from yourself.")

    target = user_repo.get_by_id(conn, target_user_id)
    if target is None:
        raise LookupError("User not found.")

    if target["role"] == "admin" and role == "user":
        if user_repo.count_active_admins(conn) <= 1:
            raise ValidationError("role", "Cannot demote the last active administrator.")

    updated = user_repo.set_role(conn, target_user_id, role)
    assert updated is not None
    audit_repo.record(
        conn,
        action="USER_ROLE_CHANGED",
        actor_user_id=actor_user_id,
        target_type="user",
        target_id=target_user_id,
        details=f"Changed role of '{target['username']}' from {target['role']} to {role}",
        ip_address=ip_address,
    )
    notification_service.notify(
        conn,
        user_id=target_user_id,
        category="admin",
        title="Account role updated",
        message=f"Your account role has been updated from {target['role'].upper()} to {role.upper()}.",
        link_url="/profile/",
    )
    return updated


def simulate_market_tick(
    conn: sqlite3.Connection,
    *,
    actor_user_id: int,
    ip_address: str = "",
) -> dict[str, object]:
    result = refresh_demo_prices(conn)
    alerts_created = notification_service.check_and_notify_watchlist_targets(conn)
    audit_repo.record(
        conn,
        action="DEMO_PRICES_REFRESHED",
        actor_user_id=actor_user_id,
        target_type="stocks",
        target_id=None,
        details=f"Simulated demo price refresh for {result['updated_stocks']} NSE stocks ({alerts_created} watchlist alerts)",
        ip_address=ip_address,
    )
    return {**result, "alerts_created": alerts_created}
