"""Integration tests for transactions CRUD, IDOR isolation, dashboard KPIs, and chart APIs."""

from __future__ import annotations

from datetime import date, timedelta

from app.repositories import transaction_repo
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
            "notes": "Test entry",
        },
        follow_redirects=True,
    )


def test_transaction_crud_chronological_validation_and_csv(auth_client_a, db_conn, user_a):
    d1 = (date.today() - timedelta(days=90)).isoformat()
    d2 = (date.today() - timedelta(days=30)).isoformat()

    res_buy = _add_tx(auth_client_a, "RELIANCE", "BUY", "10", "1200.00", d1, "20")
    assert res_buy.status_code == 200
    assert b"Recorded BUY transaction for RELIANCE" in res_buy.data

    # Selling more than available must be rejected.
    res_oversell = _add_tx(auth_client_a, "RELIANCE", "SELL", "15", "1300.00", d2)
    assert b"Insufficient shares" in res_oversell.data

    # Valid partial sell succeeds.
    res_sell = _add_tx(auth_client_a, "RELIANCE", "SELL", "4", "1350.00", d2, "10")
    assert b"Recorded SELL transaction for RELIANCE" in res_sell.data

    txs = transaction_repo.list_all_for_user(db_conn, int(user_a["id"]))
    assert len(txs) == 2
    buy_id = int(txs[0]["id"])
    sell_id = int(txs[1]["id"])

    # Deleting the BUY while the later SELL depends on it must be rejected.
    list_page = auth_client_a.get("/transactions/")
    token = extract_csrf_token(list_page.data)
    res_del_buy = auth_client_a.post(
        f"/transactions/{buy_id}/delete",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert b"Insufficient shares" in res_del_buy.data
    assert transaction_repo.get_by_id_for_user(db_conn, buy_id, int(user_a["id"])) is not None

    # Editing the BUY quantity to 2 (below the SELL of 4) must be rejected.
    edit_page = auth_client_a.get(f"/transactions/{buy_id}/edit")
    res_bad_edit = auth_client_a.post(
        f"/transactions/{buy_id}/edit",
        data={
            "csrf_token": extract_csrf_token(edit_page.data),
            "symbol": "RELIANCE",
            "tx_type": "BUY",
            "quantity": "2",
            "price_per_share": "1200.00",
            "fees": "20",
            "tx_date": d1,
            "notes": "Too small",
        },
        follow_redirects=True,
    )
    assert b"Insufficient shares" in res_bad_edit.data

    # Valid edit to 12 shares succeeds.
    res_ok_edit = auth_client_a.post(
        f"/transactions/{buy_id}/edit",
        data={
            "csrf_token": extract_csrf_token(res_bad_edit.data),
            "symbol": "RELIANCE",
            "tx_type": "BUY",
            "quantity": "12",
            "price_per_share": "1200.00",
            "fees": "20",
            "tx_date": d1,
            "notes": "Adjusted lot",
        },
        follow_redirects=True,
    )
    assert b"Updated transaction for RELIANCE" in res_ok_edit.data

    # CSV export works and includes disclaimer.
    csv_res = auth_client_a.get("/transactions/export")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.mimetype
    assert b"Demo Data" in csv_res.data
    assert b"RELIANCE" in csv_res.data

    # Filtering and sorting on transactions list work cleanly.
    filtered = auth_client_a.get(
        f"/transactions/?symbol=RELIANCE&tx_type=BUY&date_from={d1}&date_to={d2}&sort_by=quantity&sort_dir=asc"
    )
    assert filtered.status_code == 200
    assert b"RELIANCE" in filtered.data

    # Deleting the SELL first succeeds.
    res_del_sell = auth_client_a.post(
        f"/transactions/{sell_id}/delete",
        data={"csrf_token": extract_csrf_token(res_ok_edit.data)},
        follow_redirects=True,
    )
    assert b"Transaction deleted" in res_del_sell.data


def test_idor_isolation_between_users(auth_client_a, auth_client_b, db_conn, user_a):
    d1 = (date.today() - timedelta(days=20)).isoformat()
    _add_tx(auth_client_a, "TCS", "BUY", "5", "4000.00", d1)
    tx_id = int(transaction_repo.list_all_for_user(db_conn, int(user_a["id"]))[0]["id"])

    # User B cannot view edit form, modify, or delete User A's transaction.
    assert auth_client_b.get(f"/transactions/{tx_id}/edit").status_code == 404

    page_b = auth_client_b.get("/transactions/")
    token_b = extract_csrf_token(page_b.data)
    assert auth_client_b.post(
        f"/transactions/{tx_id}/edit",
        data={
            "csrf_token": token_b,
            "symbol": "TCS",
            "tx_type": "BUY",
            "quantity": "100",
            "price_per_share": "1.00",
            "fees": "0",
            "tx_date": d1,
        },
    ).status_code == 404

    assert auth_client_b.post(
        f"/transactions/{tx_id}/delete",
        data={"csrf_token": token_b},
    ).status_code == 404

    # User A's transaction remains untouched.
    still_there = transaction_repo.get_by_id_for_user(db_conn, tx_id, int(user_a["id"]))
    assert still_there is not None
    assert float(still_there["quantity"]) == 5.0

    # User B's summary API shows zero holdings.
    summary_b = auth_client_b.get("/api/portfolio/summary").get_json()
    assert summary_b["kpis"]["holdings_count"] == 0
    assert summary_b["is_demo"] is True
    assert "Demo Data" in summary_b["price_disclaimer"]


def test_dashboard_and_chart_apis_all_ranges(auth_client_a):
    d1 = (date.today() - timedelta(days=120)).isoformat()
    d2 = (date.today() - timedelta(days=40)).isoformat()
    _add_tx(auth_client_a, "INFY", "BUY", "10", "1700.00", d1)
    _add_tx(auth_client_a, "HDFCBANK", "BUY", "8", "1600.00", d2)

    dash = auth_client_a.get("/dashboard/")
    assert dash.status_code == 200
    assert b"INFY" in dash.data
    assert b"HDFCBANK" in dash.data
    assert b"Demo Data" in dash.data

    alloc = auth_client_a.get("/api/portfolio/allocation").get_json()
    assert alloc["is_demo"] is True
    assert alloc["has_data"] is True
    assert len(alloc["by_stock"]) == 2
    assert len(alloc["by_sector"]) == 2

    for rng in ("7D", "1M", "3M", "6M", "1Y", "ALL"):
        perf = auth_client_a.get(f"/api/portfolio/performance?range={rng}")
        assert perf.status_code == 200
        data = perf.get_json()
        assert data["is_demo"] is True
        assert data["range"] == rng
        assert data["has_data"] is True
        assert len(data["labels"]) == len(data["portfolio_values"]) == len(data["cost_basis"])
