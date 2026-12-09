"""Authentication, registration, and profile management business logic."""

from __future__ import annotations

import sqlite3
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from app.repositories import audit_repo, user_repo
from app.services import notification_service
from app.utils.validators import (
    ValidationError,
    validate_bio,
    validate_currency,
    validate_email,
    validate_full_name,
    validate_password,
    validate_username,
)


def hash_password(plain_password: str) -> str:
    """Hash a password using Werkzeug's strong scrypt KDF."""
    return generate_password_hash(plain_password, method="scrypt")


def verify_password(password_hash: str, plain_password: str) -> bool:
    return check_password_hash(password_hash, plain_password)


def register_user(
    conn: sqlite3.Connection,
    *,
    username: str,
    email: str,
    full_name: str,
    password: str,
    confirm_password: str,
    currency: str = "INR",
    ip_address: str = "",
) -> dict[str, Any]:
    clean_username = validate_username(username)
    clean_email = validate_email(email)
    clean_name = validate_full_name(full_name)
    clean_password = validate_password(password)
    clean_currency = validate_currency(currency)

    if clean_password != (confirm_password or ""):
        raise ValidationError("confirm_password", "Passwords do not match.")

    if user_repo.exists_username(conn, clean_username):
        raise ValidationError("username", "That username is already taken.")

    if user_repo.exists_email(conn, clean_email):
        raise ValidationError("email", "An account with that email already exists.")

    pw_hash = hash_password(clean_password)
    try:
        user = user_repo.create_user(
            conn,
            username=clean_username,
            email=clean_email,
            full_name=clean_name,
            password_hash=pw_hash,
            role="user",
            currency=clean_currency,
        )
    except sqlite3.IntegrityError as exc:
        raise ValidationError("form", "Username or email is already registered.") from exc

    audit_repo.record(
        conn,
        action="USER_REGISTERED",
        actor_user_id=int(user["id"]),
        target_type="user",
        target_id=int(user["id"]),
        details=f"New account created for {clean_username}",
        ip_address=ip_address,
    )
    notification_service.notify(
        conn,
        user_id=int(user["id"]),
        category="system",
        title="Welcome to AurumLedger",
        message="Your account is active. Prices shown are Demo Data — Not Live Market Prices.",
        link_url="/stocks/",
    )
    return user


def authenticate_user(
    conn: sqlite3.Connection,
    *,
    identifier: str,
    password: str,
    ip_address: str = "",
) -> dict[str, Any]:
    clean_identifier = (identifier or "").strip()
    if not clean_identifier or not password:
        raise ValidationError("form", "Please enter both your email/username and password.")

    user = user_repo.get_auth_by_identifier(conn, clean_identifier)
    if user is None or not verify_password(user["password_hash"], password):
        audit_repo.record(
            conn,
            action="LOGIN_FAILED",
            actor_user_id=int(user["id"]) if user else None,
            target_type="user",
            target_id=int(user["id"]) if user else None,
            details=f"Failed login attempt for '{clean_identifier[:60]}'",
            ip_address=ip_address,
        )
        raise ValidationError("form", "Invalid username/email or password.")

    if not user["is_active"]:
        audit_repo.record(
            conn,
            action="LOGIN_BLOCKED_INACTIVE",
            actor_user_id=int(user["id"]),
            target_type="user",
            target_id=int(user["id"]),
            details="Inactive user attempted to sign in",
            ip_address=ip_address,
        )
        raise ValidationError(
            "form",
            "This account has been deactivated. Please contact an administrator.",
        )

    user_repo.update_last_login(conn, int(user["id"]))
    audit_repo.record(
        conn,
        action="LOGIN_SUCCESS",
        actor_user_id=int(user["id"]),
        target_type="user",
        target_id=int(user["id"]),
        details=f"User {user['username']} signed in",
        ip_address=ip_address,
    )
    public_user = user_repo.get_by_id(conn, int(user["id"]))
    assert public_user is not None
    return public_user


def update_user_profile(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    full_name: str,
    bio: str,
    currency: str,
    ip_address: str = "",
) -> dict[str, Any]:
    clean_name = validate_full_name(full_name)
    clean_bio = validate_bio(bio)
    clean_currency = validate_currency(currency)

    updated = user_repo.update_profile(
        conn,
        user_id,
        full_name=clean_name,
        bio=clean_bio,
        currency=clean_currency,
    )
    if updated is None:
        raise ValidationError("form", "User account not found.")

    audit_repo.record(
        conn,
        action="PROFILE_UPDATED",
        actor_user_id=user_id,
        target_type="user",
        target_id=user_id,
        details=f"Profile updated (currency={clean_currency})",
        ip_address=ip_address,
    )
    notification_service.notify(
        conn,
        user_id=user_id,
        category="profile",
        title="Profile updated",
        message=f"Your profile settings were saved (display currency: {clean_currency}).",
        link_url="/profile/",
    )
    return updated


def change_user_password(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    current_password: str,
    new_password: str,
    confirm_password: str,
    ip_address: str = "",
) -> None:
    user = user_repo.get_auth_by_id(conn, user_id)
    if user is None:
        raise ValidationError("form", "User account not found.")

    if not current_password or not verify_password(user["password_hash"], current_password):
        raise ValidationError("current_password", "Current password is incorrect.")

    clean_new = validate_password(new_password, field="new_password")
    if clean_new != (confirm_password or ""):
        raise ValidationError("confirm_password", "New passwords do not match.")

    if verify_password(user["password_hash"], clean_new):
        raise ValidationError(
            "new_password",
            "New password must be different from your current password.",
        )

    user_repo.update_password_hash(conn, user_id, hash_password(clean_new))
    audit_repo.record(
        conn,
        action="PASSWORD_CHANGED",
        actor_user_id=user_id,
        target_type="user",
        target_id=user_id,
        details="User changed account password",
        ip_address=ip_address,
    )
    notification_service.notify(
        conn,
        user_id=user_id,
        category="security",
        title="Password changed",
        message="Your account password was updated successfully. Contact support if this wasn't you.",
        link_url="/profile/",
    )
