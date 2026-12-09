# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Profile management blueprint."""

from __future__ import annotations

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.config import SUPPORTED_CURRENCIES
from app.db.connection import get_db
from app.repositories import audit_repo
from app.services import auth_service, portfolio_service
from app.utils.decorators import login_required
from app.utils.validators import ValidationError

profile_bp = Blueprint("profile", __name__, url_prefix="/profile")


@profile_bp.route("/", methods=["GET"])
@login_required
def index():
    conn = get_db()
    user_id = int(g.current_user["id"])
    summary = portfolio_service.get_user_portfolio(conn, user_id)
    activities = audit_repo.list_for_user(conn, user_id, limit=15)
    return render_template(
        "profile/index.html",
        currencies=SUPPORTED_CURRENCIES,
        kpis=summary["kpis"],
        activities=activities,
    )


@profile_bp.route("/update", methods=["POST"])
@login_required
def update():
    user_id = int(g.current_user["id"])
    try:
        updated = auth_service.update_user_profile(
            get_db(),
            user_id,
            full_name=request.form.get("full_name", ""),
            bio=request.form.get("bio", ""),
            currency=request.form.get("currency", "INR"),
            ip_address=request.remote_addr or "",
        )
        g.current_user = updated
        flash("Profile settings updated.", "success")
    except ValidationError as exc:
        flash(exc.message, "error")
    return redirect(url_for("profile.index"))


@profile_bp.route("/password", methods=["POST"])
@login_required
def change_password():
    user_id = int(g.current_user["id"])
    try:
        auth_service.change_user_password(
            get_db(),
            user_id,
            current_password=request.form.get("current_password", ""),
            new_password=request.form.get("new_password", ""),
            confirm_password=request.form.get("confirm_password", ""),
            ip_address=request.remote_addr or "",
        )
        flash("Your password has been updated securely.", "success")
    except ValidationError as exc:
        flash(exc.message, "error")
    return redirect(url_for("profile.index"))
