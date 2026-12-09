# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Integration tests for stock explorer, watchlist, admin RBAC, error pages, and CLI."""

from __future__ import annotations

from app.repositories import user_repo, watchlist_repo
from tests.conftest import extract_csrf_token


def test_stock_explorer_search_filter_sort_and_history_api(auth_client_a):
    page = auth_client_a.get("/stocks/?q=TCS")
    assert page.status_code == 200
    assert b"TCS" in page.data

    filtered = auth_client_a.get("/stocks/?sector=Banking+%26+Finance")
    assert filtered.status_code == 200
    assert b"HDFCBANK" in filtered.data

    detail = auth_client_a.get("/stocks/RELIANCE")
    assert detail.status_code == 200
    assert b"Reliance Industries" in detail.data

    api = auth_client_a.get("/api/stocks?q=INFY&sort_by=price&sort_dir=desc")
    assert api.status_code == 200
    payload = api.get_json()
    assert payload["is_demo"] is True
    assert "Demo Data" in payload["price_disclaimer"]
    assert any(s["symbol"] == "INFY" for s in payload["stocks"])

    hist = auth_client_a.get("/api/stocks/TCS/history?range=3M").get_json()
    assert hist["is_demo"] is True
    assert hist["has_data"] is True
    assert len(hist["prices"]) > 10

    missing = auth_client_a.get("/api/stocks/NONEXISTENT/history")
    assert missing.status_code == 404
    assert missing.get_json()["is_demo"] is True


def test_watchlist_crud_duplicate_guard_and_idor(auth_client_a, auth_client_b, db_conn, user_a):
    page = auth_client_a.get("/watchlist/")
    token_a = extract_csrf_token(page.data)

    add_res = auth_client_a.post(
        "/watchlist/add",
        data={"csrf_token": token_a, "symbol": "SBIN", "target_price": "950.00", "notes": "Watch breakout"},
        follow_redirects=True,
    )
    assert add_res.status_code == 200
    assert b"Added SBIN to your watchlist" in add_res.data

    # Duplicate blocked.
    dup = auth_client_a.post(
        "/watchlist/add",
        data={"csrf_token": extract_csrf_token(add_res.data), "symbol": "SBIN"},
        follow_redirects=True,
    )
    assert b"already in your watchlist" in dup.data

    item_id = int(watchlist_repo.list_for_user(db_conn, int(user_a["id"]))[0]["id"])

    # User B cannot update or delete User A's watchlist item.
    token_b = extract_csrf_token(auth_client_b.get("/watchlist/").data)
    assert auth_client_b.post(
        f"/watchlist/{item_id}/update",
        data={"csrf_token": token_b, "target_price": "1.00", "notes": "Hacked"},
    ).status_code == 404
    assert auth_client_b.post(
        f"/watchlist/{item_id}/delete",
        data={"csrf_token": token_b},
    ).status_code == 404

    # User A can update and delete.
    upd = auth_client_a.post(
        f"/watchlist/{item_id}/update",
        data={"csrf_token": extract_csrf_token(dup.data), "target_price": "1000.00", "notes": "Updated"},
        follow_redirects=True,
    )
    assert b"Updated watchlist target for SBIN" in upd.data

    api_wl = auth_client_a.get("/api/watchlist").get_json()
    assert api_wl["is_demo"] is True
    assert api_wl["count"] == 1

    rem = auth_client_a.post(
        f"/watchlist/{item_id}/delete",
        data={"csrf_token": extract_csrf_token(upd.data)},
        follow_redirects=True,
    )
    assert b"Removed stock from your watchlist" in rem.data


def test_admin_rbac_self_protection_and_immediate_revocation(
    auth_client_a, admin_client, db_conn, user_a, admin_user
):
    # Normal user blocked with 403.
    assert auth_client_a.get("/admin/").status_code == 403
    assert auth_client_a.get("/admin/users").status_code == 403
    assert auth_client_a.get("/admin/audit-logs").status_code == 403

    # Admin accesses dashboard & users.
    overview = admin_client.get("/admin/")
    assert overview.status_code == 200
    token = extract_csrf_token(overview.data)

    # Admin cannot deactivate or demote self.
    self_deact = admin_client.post(
        f"/admin/users/{admin_user['id']}/toggle-status",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert b"cannot deactivate your own account" in self_deact.data.lower()

    self_demote = admin_client.post(
        f"/admin/users/{admin_user['id']}/role",
        data={"csrf_token": extract_csrf_token(self_deact.data), "role": "user"},
        follow_redirects=True,
    )
    assert b"cannot remove administrator privileges" in self_demote.data.lower()

    # Promote user_a -> admin, then demote user_a -> user.
    prom = admin_client.post(
        f"/admin/users/{user_a['id']}/role",
        data={"csrf_token": extract_csrf_token(self_demote.data), "role": "admin"},
        follow_redirects=True,
    )
    assert b"to admin" in prom.data
    assert auth_client_a.get("/admin/").status_code == 200

    # Immediate revocation upon demotion!
    demote = admin_client.post(
        f"/admin/users/{user_a['id']}/role",
        data={"csrf_token": extract_csrf_token(prom.data), "role": "user"},
        follow_redirects=True,
    )
    assert b"to user" in demote.data
    assert auth_client_a.get("/admin/").status_code == 403

    # Deactivate user_a -> active session immediately revoked!
    deact = admin_client.post(
        f"/admin/users/{user_a['id']}/toggle-status",
        data={"csrf_token": extract_csrf_token(demote.data)},
        follow_redirects=True,
    )
    assert b"deactivated" in deact.data.lower()
    assert auth_client_a.get("/dashboard/").status_code == 302

    # Reactivate user_a.
    react = admin_client.post(
        f"/admin/users/{user_a['id']}/toggle-status",
        data={"csrf_token": extract_csrf_token(deact.data)},
        follow_redirects=True,
    )
    assert b"activated" in react.data.lower()

    # Admin user list filters work.
    filtered_users = admin_client.get("/admin/users?q=aarav&role=user&status=active")
    assert filtered_users.status_code == 200
    assert b"aarav_a" in filtered_users.data

    # Refresh demo prices works.
    tick = admin_client.post(
        "/admin/refresh-demo-prices",
        data={"csrf_token": extract_csrf_token(react.data)},
        follow_redirects=True,
    )
    assert b"Simulated demo price update applied" in tick.data

    # Audit log page displays events and filters.
    logs_page = admin_client.get("/admin/audit-logs?action=DEMO_PRICES")
    assert logs_page.status_code == 200
    assert b"DEMO_PRICES_REFRESHED" in logs_page.data


def test_landing_and_health_routes(client):
    home = client.get("/")
    assert home.status_code == 200
    assert b"AurumLedger" in home.data
    assert b"Demo Data" in home.data
    assert b"RELIANCE" in home.data or b"TCS" in home.data

    health = client.get("/health")
    assert health.status_code == 200
    payload = health.get_json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
    assert payload["is_demo"] is True
    assert "Demo Data" in payload["price_disclaimer"]


def test_custom_error_pages_and_cli_commands(app, client):
    r404 = client.get("/does-not-exist")
    assert r404.status_code == 404
    assert b"Page Not Found" in r404.data

    r404_api = client.get("/api/nonexistent")
    assert r404_api.status_code == 404
    assert r404_api.get_json()["is_demo"] is True

    runner = app.test_cli_runner()
    res_init = runner.invoke(args=["init-db"])
    assert res_init.exit_code == 0

    res_seed = runner.invoke(args=["seed-db"])
    assert res_seed.exit_code == 0
    assert "Demo seed complete" in res_seed.output

    res_admin = runner.invoke(
        args=[
            "create-admin",
            "--username", "cli_admin",
            "--email", "cli_admin@example.com",
            "--full-name", "CLI Admin",
            "--password", "CliAdmin99",
        ],
        input="CliAdmin99\n",
    )
    assert res_admin.exit_code == 0
    assert "created successfully" in res_admin.output
