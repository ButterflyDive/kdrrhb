# free signals: https://194-242-56-10.sslip.io/m/gh
"""Authentication and RBAC decorators with fresh DB verification."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import abort, flash, g, jsonify, redirect, request, session, url_for

from app.db.connection import get_db
from app.repositories import user_repo


def _is_api_request() -> bool:
    return request.path.startswith("/api/") or (
        request.accept_mimetypes.best == "application/json"
        and not request.accept_mimetypes.accept_html
    )


def load_current_user() -> dict[str, Any] | None:
    """Resolve the active authenticated user freshly from SQLite."""
    user_id = session.get("user_id")
    if not user_id:
        g.current_user = None
        return None

    user = user_repo.get_by_id(get_db(), int(user_id))
    if user is None or not user["is_active"]:
        # Immediately invalidate stale/deactivated sessions.
        session.clear()
        g.current_user = None
        return None

    g.current_user = user
    return user


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Require an active authenticated user session."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = getattr(g, "current_user", None)
        if user is None:
            if _is_api_request():
                return (
                    jsonify(
                        {
                            "error": "authentication_required",
                            "message": "Please sign in to access this resource.",
                        }
                    ),
                    401,
                )
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.full_path if request.query_string else request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Require an active authenticated user whose live DB role is 'admin'."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = getattr(g, "current_user", None)
        if user is None:
            if _is_api_request():
                return (
                    jsonify(
                        {
                            "error": "authentication_required",
                            "message": "Please sign in to access this resource.",
                        }
                    ),
                    401,
                )
            flash("Please sign in with an administrator account.", "warning")
            return redirect(url_for("auth.login", next=request.path))

        # Re-check role directly against SQLite so demotion takes immediate effect.
        fresh = user_repo.get_by_id(get_db(), int(user["id"]))
        if fresh is None or not fresh["is_active"]:
            session.clear()
            g.current_user = None
            if _is_api_request():
                return jsonify({"error": "account_inactive", "message": "Account is inactive."}), 403
            flash("Your account is no longer active.", "error")
            return redirect(url_for("auth.login"))

        if fresh["role"] != "admin":
            if _is_api_request():
                return jsonify({"error": "forbidden", "message": "Administrator access required."}), 403
            abort(403)

        g.current_user = fresh
        return view(*args, **kwargs)

    return wrapped
