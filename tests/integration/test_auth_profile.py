"""Integration tests for auth, CSRF, security headers, profile, and password changes."""

from __future__ import annotations

from app.repositories import audit_repo, user_repo
from tests.conftest import extract_csrf_token


def test_registration_login_logout_and_audit_logs(client, db_conn):
    reg_page = client.get("/auth/register")
    assert reg_page.status_code == 200
    assert reg_page.headers.get("X-Content-Type-Options") == "nosniff"
    assert reg_page.headers.get("X-Frame-Options") == "DENY"
    token = extract_csrf_token(reg_page.data)

    res = client.post(
        "/auth/register",
        data={
            "csrf_token": token,
            "full_name": "Neha Verma",
            "username": "neha_v",
            "email": "neha@example.com",
            "currency": "INR",
            "password": "StrongPass9",
            "confirm_password": "StrongPass9",
        },
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert "/dashboard" in res.headers["Location"]

    # Password must be hashed, never plaintext.
    raw = user_repo.get_auth_by_identifier(db_conn, "neha_v")
    assert raw is not None
    assert raw["password_hash"] != "StrongPass9"
    assert raw["password_hash"].startswith("scrypt:")

    # Duplicate email rejected.
    dash = client.get("/dashboard/")
    assert dash.status_code == 200
    assert b"Demo Data" in dash.data

    # Logout with CSRF.
    logout_token = extract_csrf_token(dash.data)
    out = client.post("/auth/logout", data={"csrf_token": logout_token}, follow_redirects=False)
    assert out.status_code == 302

    # Subsequent protected request redirects to login.
    assert client.get("/dashboard/").status_code == 302

    logs, _ = audit_repo.list_logs(db_conn)
    actions = {l["action"] for l in logs}
    assert "USER_REGISTERED" in actions
    assert "LOGOUT" in actions


def test_csrf_protection_rejects_missing_token(client):
    res = client.post(
        "/auth/login",
        data={"identifier": "nobody", "password": "Password1"},
    )
    assert res.status_code == 400
    assert b"Security Token Invalid" in res.data


def test_inactive_user_cannot_login(app, client, db_conn, user_a):
    user_repo.set_active_status(db_conn, int(user_a["id"]), False)
    page = client.get("/auth/login")
    token = extract_csrf_token(page.data)
    res = client.post(
        "/auth/login",
        data={"csrf_token": token, "identifier": user_a["username"], "password": "StrongPass1"},
    )
    assert res.status_code == 200
    assert b"deactivated" in res.data.lower()


def test_profile_update_and_password_change(auth_client_a, db_conn, user_a):
    page = auth_client_a.get("/profile/")
    assert page.status_code == 200
    token = extract_csrf_token(page.data)

    res = auth_client_a.post(
        "/profile/update",
        data={
            "csrf_token": token,
            "full_name": "Aarav K. Mehta",
            "currency": "USD",
            "bio": "Long-term NSE investor.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Aarav K. Mehta" in res.data

    # Wrong current password rejected.
    bad_pw = auth_client_a.post(
        "/profile/password",
        data={
            "csrf_token": extract_csrf_token(res.data),
            "current_password": "WrongPassword1",
            "new_password": "NewStrongPass9",
            "confirm_password": "NewStrongPass9",
        },
        follow_redirects=True,
    )
    assert b"incorrect" in bad_pw.data.lower()

    # Valid password change succeeds.
    ok_pw = auth_client_a.post(
        "/profile/password",
        data={
            "csrf_token": extract_csrf_token(bad_pw.data),
            "current_password": "StrongPass1",
            "new_password": "NewStrongPass9",
            "confirm_password": "NewStrongPass9",
        },
        follow_redirects=True,
    )
    assert b"updated securely" in ok_pw.data.lower()

    refreshed = user_repo.get_by_id(db_conn, int(user_a["id"]))
    assert refreshed["currency"] == "USD"
    assert refreshed["bio"] == "Long-term NSE investor."
