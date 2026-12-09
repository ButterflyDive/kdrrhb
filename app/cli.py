"""Flask CLI commands for database initialization, seeding, and admin setup."""

from __future__ import annotations

import os

import click
from flask import Flask

from app.db.connection import connect_sqlite, init_schema
from app.db.seed import refresh_demo_prices, seed_demo_data
from app.repositories import audit_repo, user_repo
from app.services.auth_service import hash_password
from app.utils.validators import (
    ValidationError,
    validate_email,
    validate_full_name,
    validate_password,
    validate_username,
)


def register_cli(app: Flask) -> None:
    """Attach management CLI commands to the Flask application."""

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Create SQLite tables, constraints, and indexes idempotently."""
        db_path = app.config["DATABASE_PATH"]
        conn = connect_sqlite(db_path)
        try:
            init_schema(conn)
        finally:
            conn.close()
        click.echo(f"Initialized database schema at: {db_path}")

    @app.cli.command("seed-db")
    def seed_db_command() -> None:
        """Idempotently seed 20 NSE demo stocks and 1 year of deterministic price history."""
        db_path = app.config["DATABASE_PATH"]
        conn = connect_sqlite(db_path)
        try:
            init_schema(conn)
            result = seed_demo_data(conn)
        finally:
            conn.close()
        click.echo(
            f"Demo seed complete — {result['stocks_inserted']} new stocks, "
            f"{result['history_inserted']} new history rows "
            f"({result['total_stocks']} total catalog stocks)."
        )
        click.echo("Note: Demo Data — Not Live Market Prices.")

    @app.cli.command("refresh-demo-prices")
    def refresh_demo_prices_command() -> None:
        """Apply a simulated price tick across all demo stocks."""
        db_path = app.config["DATABASE_PATH"]
        conn = connect_sqlite(db_path)
        try:
            result = refresh_demo_prices(conn)
        finally:
            conn.close()
        click.echo(
            f"Refreshed {result['updated_stocks']} demo stock prices for {result['price_date']}."
        )

    @app.cli.command("create-admin")
    @click.option("--username", default=lambda: os.environ.get("ADMIN_USERNAME", ""), prompt=True)
    @click.option("--email", default=lambda: os.environ.get("ADMIN_EMAIL", ""), prompt=True)
    @click.option("--full-name", default=lambda: os.environ.get("ADMIN_FULL_NAME", "Portfolio Administrator"), prompt=True)
    @click.option(
        "--password",
        default=lambda: os.environ.get("ADMIN_PASSWORD", ""),
        prompt=True,
        hide_input=True,
        confirmation_prompt=True,
    )
    def create_admin_command(username: str, email: str, full_name: str, password: str) -> None:
        """Create an administrator account securely without hardcoding credentials."""
        try:
            clean_username = validate_username(username)
            clean_email = validate_email(email)
            clean_name = validate_full_name(full_name)
            clean_password = validate_password(password)
        except ValidationError as exc:
            raise click.ClickException(exc.message) from exc

        conn = connect_sqlite(app.config["DATABASE_PATH"])
        try:
            init_schema(conn)
            if user_repo.exists_username(conn, clean_username):
                raise click.ClickException(f"Username '{clean_username}' already exists.")
            if user_repo.exists_email(conn, clean_email):
                raise click.ClickException(f"Email '{clean_email}' already exists.")

            admin = user_repo.create_user(
                conn,
                username=clean_username,
                email=clean_email,
                full_name=clean_name,
                password_hash=hash_password(clean_password),
                role="admin",
                currency="INR",
                bio="Platform Administrator",
            )
            audit_repo.record(
                conn,
                action="ADMIN_CREATED_CLI",
                actor_user_id=int(admin["id"]),
                target_type="user",
                target_id=int(admin["id"]),
                details=f"Admin account '{clean_username}' created via CLI",
            )
        finally:
            conn.close()

        click.echo(f"Administrator account '{clean_username}' created successfully.")
