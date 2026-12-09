"""Integration tests covering error handlers, decorators, CLI, and blueprint edge paths."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from flask import abort

from app import create_app
from app.repositories import notification_repo, transaction_repo, user_repo
from app.services import notification_service, transaction_service
from app.utils.decorators import admin_required
from tests.conftest import extract_csrf_token


def test_production_app_factory_and_api_error_handlers(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "prod-test-secret-value-at-least-32-chars-long")
    db_file = tmp_path / "prod_test.db"
    prod_app = create_app("production", config_overrides={"DATABASE_PATH": str(db_file)})
    assert prod_app.config["DEBUG"] is False

    # Register temporary test routes to verify JSON & HTML 400/405/500 handlers.
    @prod_app.route("/api/boom-400")
    def api_400():
        abort(400)

    @prod_app.route("/api/boom-500")
    def api_500():
        abort(500)

    @prod_app.route("/html-400")
    def html_400():
        abort(400)

    @prod_app.route("/html-500")
    def html_500():
        abort(500)

    c = prod_app.test_client()
    assert c.get("/api/boom-400").status_code == 400
    assert c.get("/api/boom-400").get_json()["is_demo"] is True
    assert c.get("/api/boom-500").status_code == 500
    assert c.get("/api/health-only", headers={}).status_code == 404
    assert c.post("/health").status_code == 405
    assert c.get("/html-400").status_code == 400
    assert c.get("/html-500").status_code == 500

    # Context processor exception fallback when DB snapshot fails.
    with monkeypatch.context() as mp:
        mp.setattr(notification_service, "get_header_snapshot", lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("db down")))
        with c.session_transaction() as sess:
            sess["user_id"] = 1
        # Even without matching user row, context processor runs safely on landing page.
        res = c.get("/")
        assert res.status_code == 200


def test_context_processor_exception_branch_with_active_user(auth_client_a, monkeypatch):
    def explode(*_a, **_kw):
        raise RuntimeError("snapshot error")

    monkeypatch.setattr(notification_service, "get_header_snapshot", explode)
    res = auth_client_a.get("/dashboard/")
    assert res.status_code == 200


def test_decorators_api_and_admin_inactive_branches(tmp_path):
    dec_db = tmp_path / "dec_test.db"
    dec_app = create_app("testing", config_overrides={"DATABASE_PATH": str(dec_db)})
    from app.db.connection import connect_sqlite, init_schema
    from app.services.auth_service import hash_password

    conn = connect_sqlite(str(dec_db))
    init_schema(conn)
    user = user_repo.create_user(
        conn,
        username="dec_user",
        email="dec@example.com",
        full_name="Decorator User",
        password_hash=hash_password("StrongPass1"),
        role="user",
    )
    conn.close()

    @dec_app.route("/api/admin-only-test")
    @admin_required
    def api_admin_only():
        return {"ok": True}

    @dec_app.route("/admin-html-test")
    @admin_required
    def html_admin_only():
        return "ok"

    anon = dec_app.test_client()
    # Unauthenticated HTML & API requests.
    assert anon.get("/admin-html-test").status_code == 302
    assert anon.get("/api/admin-only-test").status_code == 401
    assert anon.get("/api/portfolio/summary").status_code == 401

    user_c = dec_app.test_client()
    with user_c.session_transaction() as sess:
        sess["user_id"] = int(user["id"])

    # Non-admin user receives JSON 403 on admin API.
    assert user_c.get("/api/admin-only-test").status_code == 403

    # Simulate user becoming inactive mid-request inside @admin_required.
    orig_get_by_id = user_repo.get_by_id
    calls = {"n": 0}

    def flip_inactive(c, uid):
        calls["n"] += 1
        row = orig_get_by_id(c, uid)
        if row and calls["n"] >= 2:
            copy = dict(row)
            copy["is_active"] = 0
            return copy
        return row

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(user_repo, "get_by_id", flip_inactive)
        assert user_c.get("/api/admin-only-test").status_code == 403

    calls["n"] = 0
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(user_repo, "get_by_id", flip_inactive)
        with user_c.session_transaction() as sess:
            sess["user_id"] = int(user["id"])
        assert user_c.get("/admin-html-test").status_code == 302


def test_cli_refresh_and_create_admin_error_paths(app, user_a):
    runner = app.test_cli_runner()

    res_refresh = runner.invoke(args=["refresh-demo-prices"])
    assert res_refresh.exit_code == 0
    assert "Refreshed 20" in res_refresh.output

    # Invalid username triggers ValidationError ClickException.
    bad = runner.invoke(
        args=[
            "create-admin",
            "--username", "1bad",
            "--email", "bad@example.com",
            "--full-name", "Bad Admin",
            "--password", "StrongPass9",
        ],
        input="StrongPass9\n",
    )
    assert bad.exit_code != 0

    # Duplicate username.
    dup_u = runner.invoke(
        args=[
            "create-admin",
            "--username", user_a["username"],
            "--email", "newmail@example.com",
            "--full-name", "Dup Admin",
            "--password", "StrongPass9",
        ],
        input="StrongPass9\n",
    )
    assert dup_u.exit_code != 0 and "already exists" in dup_u.output

    # Duplicate email.
    dup_e = runner.invoke(
        args=[
            "create-admin",
            "--username", "unique_adm",
            "--email", user_a["email"],
            "--full-name", "Dup Email Admin",
            "--password", "StrongPass9",
        ],
        input="StrongPass9\n",
    )
    assert dup_e.exit_code != 0 and "already exists" in dup_e.output


def test_blueprint_edge_paths(auth_client_a, admin_client, db_conn, user_a, monkeypatch):
    # Authenticated landing redirects to dashboard.
    assert auth_client_a.get("/").status_code == 302

    # Authenticated user visiting /auth/register & /auth/login redirects to dashboard.
    assert auth_client_a.get("/auth/register").status_code == 302
    assert auth_client_a.get("/auth/login").status_code == 302

    # Login with safe local next URL and register validation error via fresh client.
    fresh = auth_client_a.application.test_client()
    reg_page = fresh.get("/auth/register")
    bad_reg = fresh.post(
        "/auth/register",
        data={
            "csrf_token": extract_csrf_token(reg_page.data),
            "full_name": "X",
            "username": "bad",
            "email": "invalid",
            "currency": "INR",
            "password": "weak",
            "confirm_password": "weak",
        },
    )
    assert bad_reg.status_code == 200

    # External next URL rejected safely; valid local next URL honored.
    login_ext = fresh.get("/auth/login?next=https://evil.example/phish")
    assert b"evil.example" not in login_ext.data
    login_ok = fresh.get("/auth/login?next=/watchlist/")
    res_next = fresh.post(
        "/auth/login",
        data={
            "csrf_token": extract_csrf_token(login_ok.data),
            "identifier": user_a["username"],
            "password": "StrongPass1",
            "next": "/watchlist/",
        },
        follow_redirects=False,
    )
    assert res_next.status_code == 302 and res_next.headers["Location"].endswith("/watchlist/")

    # Admin nonexistent user 404s.
    adm_token = extract_csrf_token(admin_client.get("/admin/users").data)
    assert admin_client.post("/admin/users/999999/toggle-status", data={"csrf_token": adm_token}).status_code == 404
    assert admin_client.post("/admin/users/999999/role", data={"csrf_token": adm_token, "role": "admin"}).status_code == 404

    # HTML notifications mark-read & mark-all-read.
    n1 = notification_repo.create_notification(
        db_conn, user_id=int(user_a["id"]), category="info", title="Note 1", message="Hello"
    )
    notif_token = extract_csrf_token(auth_client_a.get("/notifications/").data)
    assert auth_client_a.post(f"/notifications/{n1['id']}/read", data={"csrf_token": notif_token}).status_code == 302
    assert auth_client_a.post("/notifications/read-all", data={"csrf_token": notif_token}).status_code == 302

    # Profile validation error flash path.
    prof_token = extract_csrf_token(auth_client_a.get("/profile/").data)
    bad_prof = auth_client_a.post(
        "/profile/update",
        data={"csrf_token": prof_token, "full_name": "A", "bio": "", "currency": "INR"},
        follow_redirects=True,
    )
    assert bad_prof.status_code == 200 and b"between 2 and 100" in bad_prof.data

    # Stock detail 404.
    assert auth_client_a.get("/stocks/DOESNOTEXIST").status_code == 404

    # Transactions add preselected symbol & invalid type fallback + edit LookupError 404.
    add_page = auth_client_a.get("/transactions/add?symbol=TCS&type=INVALID")
    assert add_page.status_code == 200 and b"TCS" in add_page.data
    tx = transaction_service.add_transaction(
        db_conn,
        int(user_a["id"]),
        symbol="TCS",
        tx_type="BUY",
        quantity="1",
        price_per_share="4000",
        tx_date=(date.today() - timedelta(days=2)).isoformat(),
    )
    tx_token = extract_csrf_token(auth_client_a.get(f"/transactions/{tx['id']}/edit").data)
    with monkeypatch.context() as mp:
        mp.setattr(transaction_service, "edit_transaction", lambda *_a, **_kw: (_ for _ in ()).throw(LookupError("gone")))
        assert (
            auth_client_a.post(
                f"/transactions/{tx['id']}/edit",
                data={
                    "csrf_token": tx_token,
                    "symbol": "TCS",
                    "tx_type": "BUY",
                    "quantity": "1",
                    "price_per_share": "4000",
                    "fees": "0",
                    "tx_date": (date.today() - timedelta(days=2)).isoformat(),
                },
            ).status_code
            == 404
        )

    # Watchlist _safe_back with external, internal, and relative invalid referrers + update ValidationError.
    wl_page = auth_client_a.get("/watchlist/")
    wl_token = extract_csrf_token(wl_page.data)
    r_ext = auth_client_a.post(
        "/watchlist/add",
        data={"csrf_token": wl_token, "symbol": "NTPC", "next": "https://evil.example/x"},
        follow_redirects=False,
    )
    assert r_ext.status_code == 302 and r_ext.headers["Location"].endswith("/watchlist/")

    r_int = auth_client_a.post(
        "/watchlist/add",
        data={"csrf_token": wl_token, "symbol": "WIPRO", "next": "/stocks/?q=WIPRO"},
        follow_redirects=False,
    )
    assert r_int.status_code == 302 and "/stocks/?q=WIPRO" in r_int.headers["Location"]

    r_rel = auth_client_a.post(
        "/watchlist/add",
        data={"csrf_token": wl_token, "symbol": "ITC", "next": "relative/path"},
        follow_redirects=False,
    )
    assert r_rel.status_code == 302 and r_rel.headers["Location"].endswith("/watchlist/")

    ntpc = db_conn.execute(
        "SELECT w.id FROM watchlist w JOIN stocks s ON s.id = w.stock_id WHERE w.user_id = ? AND s.symbol = 'NTPC'",
        (int(user_a["id"]),),
    ).fetchone()
    bad_wl = auth_client_a.post(
        f"/watchlist/{int(ntpc['id'])}/update",
        data={"csrf_token": wl_token, "target_price": "-5", "notes": "bad"},
        follow_redirects=True,
    )
    assert bad_wl.status_code == 200 and b"greater than zero" in bad_wl.data
