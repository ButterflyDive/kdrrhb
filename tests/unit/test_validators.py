"""Unit tests for validators, formatting, password hashing, and sort whitelists."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.services.auth_service import hash_password, verify_password
from app.utils.formatting import format_currency
from app.utils.validators import (
    ValidationError,
    normalize_sort,
    validate_currency,
    validate_decimal,
    validate_email,
    validate_iso_date,
    validate_password,
    validate_tx_type,
    validate_username,
)


def test_password_hashing_uses_scrypt_and_verifies():
    hashed = hash_password("SecurePass123")
    assert hashed.startswith("scrypt:")
    assert hashed != "SecurePass123"
    assert verify_password(hashed, "SecurePass123") is True
    assert verify_password(hashed, "WrongPass123") is False


def test_validators_accept_valid_inputs():
    assert validate_username("Rohan_99") == "Rohan_99"
    assert validate_email("  TEST@Example.COM ") == "test@example.com"
    assert validate_currency("inr") == "INR"
    assert validate_tx_type("buy") == "BUY"
    assert validate_decimal("1,250.456", field="p", label="Price", strictly_positive=True, places=2) == Decimal("1250.46")
    assert validate_iso_date("2026-01-15") == "2026-01-15"


@pytest.mark.parametrize(
    "bad_pw",
    ["short1A", "alllowercase1", "ALLUPPERCASE1", "NoDigitsHere"],
)
def test_password_validator_rejects_weak_passwords(bad_pw):
    with pytest.raises(ValidationError):
        validate_password(bad_pw)


def test_date_validator_rejects_future_date():
    with pytest.raises(ValidationError):
        validate_iso_date("2099-01-01", allow_future=False)


def test_sort_whitelist_blocks_sql_injection():
    allowed = {"symbol": "symbol", "price": "current_price"}
    key, direction, expr = normalize_sort(
        "symbol; DROP TABLE users;--",
        "DESC; --",
        allowed,
        default_key="symbol",
        default_dir="asc",
    )
    assert key == "symbol"
    assert direction == "desc" or direction == "asc"
    assert expr == "symbol"


def test_indian_currency_formatting():
    assert format_currency("1234567.89", "INR") == "₹12,34,567.89"
    assert format_currency("-5000", "INR") == "-₹5,000.00"
    assert format_currency("250.5", "INR", signed=True) == "+₹250.50"
    assert format_currency("1234567.89", "USD") == "$1,234,567.89"
