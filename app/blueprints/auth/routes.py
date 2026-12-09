# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Authentication blueprint: register, login, logout."""

from __future__ import annotations

from urllib.parse import urlparse

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from app.config import SUPPORTED_CURRENCIES
from app.db.connection import get_db
from app.repositories import audit_repo
from app.services import auth_service
from app.utils.validators import ValidationError

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _safe_next_url(raw_next: str | None) -> str | None:
    if not raw_next:
        return None
    parsed = urlparse(raw_next)
    if parsed.scheme or parsed.netloc or not raw_next.startswith("/"):
        return None
    return raw_next


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if getattr(g, "current_user", None) is not None:
        return redirect(url_for("dashboard.index"))

    form_data = {
        "username": "",
        "email": "",
        "full_name": "",
        "currency": "INR",
    }
    errors: dict[str, str] = {}

    if request.method == "POST":
        form_data = {
            "username": request.form.get("username", "").strip(),
            "email": request.form.get("email", "").strip(),
            "full_name": request.form.get("full_name", "").strip(),
            "currency": request.form.get("currency", "INR").strip().upper(),
        }
        try:
            user = auth_service.register_user(
                get_db(),
                username=form_data["username"],
                email=form_data["email"],
                full_name=form_data["full_name"],
                password=request.form.get("password", ""),
                confirm_password=request.form.get("confirm_password", ""),
                currency=form_data["currency"],
                ip_address=request.remote_addr or "",
            )
            session.clear()
            session.permanent = True
            session["user_id"] = int(user["id"])
            flash(f"Welcome to AurumLedger, {user['full_name']}! Your account is ready.", "success")
            return redirect(url_for("dashboard.index"))
        except ValidationError as exc:
            errors[exc.field] = exc.message
            flash(exc.message, "error")

    return render_template(
        "auth/register.html",
        form_data=form_data,
        errors=errors,
        currencies=SUPPORTED_CURRENCIES,
    )


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if getattr(g, "current_user", None) is not None:
        return redirect(url_for("dashboard.index"))

    identifier = ""
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        try:
            user = auth_service.authenticate_user(
                get_db(),
                identifier=identifier,
                password=request.form.get("password", ""),
                ip_address=request.remote_addr or "",
            )
            session.clear()
            session.permanent = True
            session["user_id"] = int(user["id"])
            flash(f"Welcome back, {user['full_name']}.", "success")

            next_url = _safe_next_url(request.args.get("next") or request.form.get("next"))
            if next_url:
                return redirect(next_url)
            if user["role"] == "admin":
                return redirect(url_for("admin.index"))
            return redirect(url_for("dashboard.index"))
        except ValidationError as exc:
            flash(exc.message, "error")

    return render_template(
        "auth/login.html",
        identifier=identifier,
        next_url=_safe_next_url(request.args.get("next")),
    )


@auth_bp.route("/logout", methods=["POST"])
def logout():
    user = getattr(g, "current_user", None)
    if user is not None:
        audit_repo.record(
            get_db(),
            action="LOGOUT",
            actor_user_id=int(user["id"]),
            target_type="user",
            target_id=int(user["id"]),
            details=f"User {user['username']} signed out",
            ip_address=request.remote_addr or "",
        )
    session.clear()
    flash("You have been signed out securely.", "info")
    return redirect(url_for("auth.login"))
