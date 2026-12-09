# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Integration tests for upgraded AurumLedger features."""

from __future__ import annotations

from datetime import date, timedelta

from app.repositories import notification_repo, stock_repo, transaction_repo
from tests.conftest import extract_csrf_token


def _add_tx(client, symbol: str, tx_type: str, qty: str, price: str, tx_date: str, fees: str = "0"):
    page = client.get("/transactions/add")
    token = extract_csrf_token(page.data)
    return client.post(
        "/transactions/add",
        data={
            "csrf_token": token,
            "symbol": symbol,
            "tx_type": tx_type,
            "quantity": qty,
            "price_per_share": price,
            "fees": fees,
            "tx_date": tx_date,
            "notes": "Upgrade test trade",
        },
        follow_redirects=True,
    )


def test_notifications_lifecycle_triggers_and_idor(
    auth_client_a, auth_client_b, admin_client, db_conn, user_a, user_b
):
    d1 = (date.today() - timedelta(days=30)).isoformat()
    _add_tx(auth_client_a, "RELIANCE", "BUY", "5", "1200.00", d1)

    # BUY created a trade notification for user_a.
    notifs_a, total_a = notification_repo.list_paginated(db_conn, int(user_a["id"]))
    assert total_a >= 1
    assert any(n["category"] == "trade" and "RELIANCE" in n["title"] for n in notifs_a)
    trade_notif_id = int(notifs_a[0]["id"])

    # Watchlist with target price below current demo price triggers target-reached alert.
    stock = stock_repo.get_by_symbol(db_conn, "TCS")
    low_target = f"{max(1.0, float(stock['current_price']) - 100.0):.2f}"
    wl_page = auth_client_a.get("/watchlist/")
    auth_client_a.post(
        "/watchlist/add",
        data={
            "csrf_token": extract_csrf_token(wl_page.data),
            "symbol": "TCS",
            "target_price": low_target,
            "notes": "Target already hit",
        },
        follow_redirects=True,
    )
    notifs_after, _ = notification_repo.list_paginated(db_conn, int(user_a["id"]), category="watchlist")
    assert len(notifs_after) == 1
    assert "target reached" in notifs_after[0]["title"].lower()

    # Profile update triggers profile notification.
    prof = auth_client_a.get("/profile/")
    auth_client_a.post(
        "/profile/update",
        data={
            "csrf_token": extract_csrf_token(prof.data),
            "full_name": "Aarav Upgraded",
            "currency": "INR",
            "bio": "Active investor",
        },
        follow_redirects=True,
    )
    prof_notifs, _ = notification_repo.list_paginated(db_conn, int(user_a["id"]), category="profile")
    assert len(prof_notifs) >= 1

    # User B cannot read or delete User A's notification (IDOR isolation).
    token_b = extract_csrf_token(auth_client_b.get("/notifications/").data)
    assert auth_client_b.post(
        f"/notifications/{trade_notif_id}/read", data={"csrf_token": token_b}
    ).status_code == 404
    assert auth_client_b.post(
        f"/notifications/{trade_notif_id}/delete", data={"csrf_token": token_b}
    ).status_code == 404
    assert auth_client_b.post(
        f"/api/notifications/{trade_notif_id}/read",
        headers={"X-CSRFToken": token_b},
    ).status_code == 404

    # API mark-read & mark-all-read work for User A with CSRF token.
    api_list = auth_client_a.get("/api/notifications").get_json()
    assert api_list["is_demo"] is True
    assert api_list["unread_count"] >= 3

    notif_page = auth_client_a.get("/notifications/?status=unread")
    assert notif_page.status_code == 200
    token_a = extract_csrf_token(notif_page.data)

    r_one = auth_client_a.post(
        f"/api/notifications/{trade_notif_id}/read",
        headers={"X-CSRFToken": token_a},
    )
    assert r_one.status_code == 200
    assert r_one.get_json()["unread_count"] == api_list["unread_count"] - 1

    r_all = auth_client_a.post(
        "/api/notifications/read-all",
        headers={"X-CSRFToken": token_a},
    )
    assert r_all.status_code == 200
    assert r_all.get_json()["unread_count"] == 0

    # Delete works for owner.
    del_res = auth_client_a.post(
        f"/notifications/{trade_notif_id}/delete",
        data={"csrf_token": token_a},
        follow_redirects=True,
    )
    assert del_res.status_code == 200
    assert b"Notification deleted" in del_res.data

    # Admin action notifies target user.
    admin_users = admin_client.get("/admin/users")
    admin_client.post(
        f"/admin/users/{user_b['id']}/role",
        data={"csrf_token": extract_csrf_token(admin_users.data), "role": "admin"},
        follow_redirects=True,
    )
    b_notifs, _ = notification_repo.list_paginated(db_conn, int(user_b["id"]), category="admin")
    assert len(b_notifs) >= 1


def test_transaction_detail_dashboard_spotlights_and_watchlist_filters(
    auth_client_a, auth_client_b, db_conn, user_a
):
    d1 = (date.today() - timedelta(days=50)).isoformat()
    d2 = (date.today() - timedelta(days=20)).isoformat()
    _add_tx(auth_client_a, "INFY", "BUY", "10", "1500.00", d1, "15")
    _add_tx(auth_client_a, "SBIN", "BUY", "5", "950.00", d2, "5")

    txs = transaction_repo.list_all_for_user(db_conn, int(user_a["id"]))
    tx_id = int(txs[0]["id"])

    # Transaction detail renders for owner and blocks User B with 404.
    detail = auth_client_a.get(f"/transactions/{tx_id}")
    assert detail.status_code == 200
    assert b"Order Record" in detail.data
    assert b"Position" in detail.data
    assert auth_client_b.get(f"/transactions/{tx_id}").status_code == 404

    # Dashboard includes Daily P&L, Best/Lowest Performer, Investment vs Value, Top Holdings & Activity.
    dash = auth_client_a.get("/dashboard/")
    assert dash.status_code == 200
    for marker in [
        b"Daily Profit / Loss",
        b"Best Performer",
        b"Lowest Performer",
        b"Investment vs Current Value",
        b"Top Holdings",
        b"Recent Activity",
        b"investedVsValueChart",
        b"comparisonData",
    ]:
        assert marker in dash.data

    # Watchlist filtering, sorting & target comparison on stock detail.
    wl_page = auth_client_a.get("/watchlist/")
    token = extract_csrf_token(wl_page.data)
    auth_client_a.post(
        "/watchlist/add",
        data={"csrf_token": token, "symbol": "HDFCBANK", "target_price": "99999.00"},
        follow_redirects=True,
    )
    auth_client_a.post(
        "/watchlist/add",
        data={"csrf_token": token, "symbol": "ITC", "target_price": "10.00"},
        follow_redirects=True,
    )
    filtered = auth_client_a.get("/watchlist/?status=reached&sort_by=price&sort_dir=desc")
    assert filtered.status_code == 200
    assert b"ITC" in filtered.data
    assert b"Tracked Stocks" in filtered.data

    detail_stock = auth_client_a.get("/stocks/ITC")
    assert detail_stock.status_code == 200
    assert b"Watchlist Target Comparison" in detail_stock.data
    assert b"Target Reached" in detail_stock.data

    # Profile includes real Account Activity History.
    prof = auth_client_a.get("/profile/")
    assert prof.status_code == 200
    assert b"Account Activity History" in prof.data
    assert b"TX_CREATED" in prof.data


def test_admin_overview_system_health_and_most_tracked(admin_client):
    overview = admin_client.get("/admin/")
    assert overview.status_code == 200
    assert b"System Health" in overview.data
    assert b"Most Tracked Stocks" in overview.data
    assert b"Admin Activity History" in overview.data
    assert b"Python Runtime" in overview.data
    assert b"CSRF Protection" in overview.data
