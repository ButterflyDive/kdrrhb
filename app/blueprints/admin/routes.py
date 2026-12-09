# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Admin blueprint: overview, user management, demo price refresh, audit logs."""

from __future__ import annotations

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for

from app.db.connection import get_db
from app.repositories import audit_repo, user_repo
from app.services import admin_service
from app.utils.decorators import admin_required
from app.utils.validators import ValidationError, parse_positive_int

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@admin_required
def index():
    overview = admin_service.get_overview(get_db())
    return render_template("admin/index.html", overview=overview)


@admin_bp.route("/users")
@admin_required
def users():
    search = request.args.get("q", "").strip()
    role = request.args.get("role", "").strip().lower()
    status = request.args.get("status", "").strip().lower()
    page = parse_positive_int(request.args.get("page"), default=1)
    per_page = current_app.config["DEFAULT_PAGE_SIZE"]

    user_list, total = user_repo.list_users(
        get_db(),
        search=search,
        role=role,
        status=status,
        page=page,
        per_page=per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return render_template(
        "admin/users.html",
        users=user_list,
        total=total,
        page=page,
        total_pages=total_pages,
        filters={"q": search, "role": role, "status": status},
    )


@admin_bp.route("/users/<int:user_id>/toggle-status", methods=["POST"])
@admin_required
def toggle_status(user_id: int):
    try:
        updated = admin_service.toggle_user_active(
            get_db(),
            actor_user_id=int(g.current_user["id"]),
            target_user_id=user_id,
            ip_address=request.remote_addr or "",
        )
        label = "activated" if updated["is_active"] else "deactivated"
        flash(f"User '{updated['username']}' has been {label}.", "success")
    except LookupError:
        abort(404)
    except ValidationError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def update_role(user_id: int):
    try:
        updated = admin_service.change_user_role(
            get_db(),
            actor_user_id=int(g.current_user["id"]),
            target_user_id=user_id,
            new_role=request.form.get("role", ""),
            ip_address=request.remote_addr or "",
        )
        flash(f"Updated role for '{updated['username']}' to {updated['role']}.", "success")
    except LookupError:
        abort(404)
    except ValidationError as exc:
        flash(exc.message, "error")
    return redirect(url_for("admin.users"))


@admin_bp.route("/refresh-demo-prices", methods=["POST"])
@admin_required
def refresh_demo_prices():
    result = admin_service.simulate_market_tick(
        get_db(),
        actor_user_id=int(g.current_user["id"]),
        ip_address=request.remote_addr or "",
    )
    flash(
        f"Simulated demo price update applied to {result['updated_stocks']} NSE stocks "
        f"({result.get('alerts_created', 0)} watchlist target alert(s) triggered). "
        "Reminder: Demo Data — Not Live Market Prices.",
        "success",
    )
    return redirect(url_for("admin.index"))


@admin_bp.route("/audit-logs")
@admin_required
def audit_logs():
    action_filter = request.args.get("action", "").strip()
    page = parse_positive_int(request.args.get("page"), default=1)
    per_page = 20

    logs, total = audit_repo.list_logs(
        get_db(),
        action_filter=action_filter,
        page=page,
        per_page=per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return render_template(
        "admin/audit_logs.html",
        logs=logs,
        total=total,
        page=page,
        total_pages=total_pages,
        action_filter=action_filter,
    )
