# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
"""Pytest fixtures with isolated temporary SQLite databases per test."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from app.db.connection import connect_sqlite, init_schema
from app.db.seed import seed_demo_data
from app.repositories import user_repo
from app.services.auth_service import hash_password

CSRF_META_RE = re.compile(r'<meta\s+name="csrf-token"\s+content="([^"]+)"')
CSRF_INPUT_RE = re.compile(r'name="csrf_token"\s+value="([^"]+)"')


def extract_csrf_token(html: bytes | str) -> str:
    text = html.decode("utf-8") if isinstance(html, bytes) else html
    match = CSRF_META_RE.search(text) or CSRF_INPUT_RE.search(text)
    assert match is not None, "Expected CSRF token in HTML response."
    return match.group(1)


@pytest.fixture()
def app(tmp_path: Path) -> Flask:
    db_file = tmp_path / "test_portfolio.db"
    application = create_app(
        "testing",
        config_overrides={
            "DATABASE_PATH": str(db_file),
            "WTF_CSRF_ENABLED": True,
        },
    )
    conn = connect_sqlite(str(db_file))
    try:
        init_schema(conn)
        seed_demo_data(conn)
    finally:
        conn.close()
    yield application


@pytest.fixture()
def db_conn(app: Flask):
    conn = connect_sqlite(app.config["DATABASE_PATH"])
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture()
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture()
def make_user(app: Flask):
    def _create(
        username: str = "investor1",
        email: str = "investor1@example.com",
        full_name: str = "Investor One",
        password: str = "StrongPass1",
        role: str = "user",
        currency: str = "INR",
    ) -> dict[str, Any]:
        conn = connect_sqlite(app.config["DATABASE_PATH"])
        try:
            user = user_repo.create_user(
                conn,
                username=username,
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                role=role,
                currency=currency,
            )
            return user
        finally:
            conn.close()

    return _create


def login_client(client: FlaskClient, identifier: str, password: str) -> None:
    page = client.get("/auth/login")
    token = extract_csrf_token(page.data)
    res = client.post(
        "/auth/login",
        data={
            "csrf_token": token,
            "identifier": identifier,
            "password": password,
        },
        follow_redirects=False,
    )
    assert res.status_code == 302


@pytest.fixture()
def user_a(make_user) -> dict[str, Any]:
    return make_user("aarav_a", "aarav@example.com", "Aarav Mehta", "StrongPass1", role="user")


@pytest.fixture()
def user_b(make_user) -> dict[str, Any]:
    return make_user("diya_b", "diya@example.com", "Diya Kapoor", "StrongPass2", role="user")


@pytest.fixture()
def admin_user(make_user) -> dict[str, Any]:
    return make_user("admin_one", "admin@example.com", "Admin User", "AdminPass9", role="admin")


@pytest.fixture()
def auth_client_a(app: Flask, user_a: dict[str, Any]) -> FlaskClient:
    c = app.test_client()
    login_client(c, user_a["username"], "StrongPass1")
    return c


@pytest.fixture()
def auth_client_b(app: Flask, user_b: dict[str, Any]) -> FlaskClient:
    c = app.test_client()
    login_client(c, user_b["username"], "StrongPass2")
    return c


@pytest.fixture()
def admin_client(app: Flask, admin_user: dict[str, Any]) -> FlaskClient:
    c = app.test_client()
    login_client(c, admin_user["username"], "AdminPass9")
    return c
