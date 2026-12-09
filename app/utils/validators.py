# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Input validation helpers returning clear, user-friendly errors."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from app.config import SUPPORTED_CURRENCIES

USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{2,29}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
SYMBOL_RE = re.compile(r"^[A-Z0-9&\-]{1,20}$")
PASSWORD_UPPER_RE = re.compile(r"[A-Z]")
PASSWORD_LOWER_RE = re.compile(r"[a-z]")
PASSWORD_DIGIT_RE = re.compile(r"\d")


class ValidationError(ValueError):
    """Raised when user-supplied input fails domain validation."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


def validate_username(raw: str | None) -> str:
    value = (raw or "").strip()
    if not USERNAME_RE.match(value):
        raise ValidationError(
            "username",
            "Username must be 3–30 characters, start with a letter, and contain only letters, numbers, or underscores.",
        )
    return value


def validate_email(raw: str | None) -> str:
    value = (raw or "").strip().lower()
    if len(value) > 254 or not EMAIL_RE.match(value):
        raise ValidationError("email", "Please enter a valid email address.")
    return value


def validate_full_name(raw: str | None) -> str:
    value = " ".join((raw or "").strip().split())
    if len(value) < 2 or len(value) > 100:
        raise ValidationError("full_name", "Full name must be between 2 and 100 characters.")
    return value


def validate_bio(raw: str | None) -> str:
    value = (raw or "").strip()
    if len(value) > 400:
        raise ValidationError("bio", "Bio must be 400 characters or fewer.")
    return value


def validate_currency(raw: str | None) -> str:
    value = (raw or "INR").strip().upper()
    if value not in SUPPORTED_CURRENCIES:
        raise ValidationError(
            "currency",
            f"Currency must be one of: {', '.join(sorted(SUPPORTED_CURRENCIES.keys()))}.",
        )
    return value


def validate_password(raw: str | None, field: str = "password") -> str:
    value = raw or ""
    if len(value) < 8:
        raise ValidationError(field, "Password must be at least 8 characters long.")
    if len(value) > 128:
        raise ValidationError(field, "Password must be 128 characters or fewer.")
    if not PASSWORD_UPPER_RE.search(value):
        raise ValidationError(field, "Password must include at least one uppercase letter.")
    if not PASSWORD_LOWER_RE.search(value):
        raise ValidationError(field, "Password must include at least one lowercase letter.")
    if not PASSWORD_DIGIT_RE.search(value):
        raise ValidationError(field, "Password must include at least one number.")
    return value


def validate_symbol(raw: str | None) -> str:
    value = (raw or "").strip().upper()
    if not SYMBOL_RE.match(value):
        raise ValidationError("symbol", "Invalid stock symbol format.")
    return value


def validate_tx_type(raw: str | None) -> str:
    value = (raw or "").strip().upper()
    if value not in {"BUY", "SELL"}:
        raise ValidationError("tx_type", "Transaction type must be BUY or SELL.")
    return value


def validate_decimal(
    raw: str | int | float | Decimal | None,
    *,
    field: str,
    label: str,
    min_value: Decimal | None = None,
    strictly_positive: bool = False,
    max_value: Decimal | None = None,
    places: int = 4,
) -> Decimal:
    text = str(raw if raw is not None else "").strip().replace(",", "")
    if not text:
        raise ValidationError(field, f"{label} is required.")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValidationError(field, f"{label} must be a valid number.") from exc

    if not value.is_finite():
        raise ValidationError(field, f"{label} must be a finite number.")
    if strictly_positive and value <= Decimal("0"):
        raise ValidationError(field, f"{label} must be greater than zero.")
    if min_value is not None and value < min_value:
        raise ValidationError(field, f"{label} must be at least {min_value}.")
    if max_value is not None and value > max_value:
        raise ValidationError(field, f"{label} must not exceed {max_value}.")

    quantum = Decimal("1").scaleb(-places)
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def validate_iso_date(
    raw: str | None,
    *,
    field: str = "tx_date",
    label: str = "Transaction date",
    allow_future: bool = False,
    min_year: int = 1990,
) -> str:
    text = (raw or "").strip()
    if not text:
        raise ValidationError(field, f"{label} is required.")
    try:
        parsed = date.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError(field, f"{label} must use YYYY-MM-DD format.") from exc

    if parsed.year < min_year:
        raise ValidationError(field, f"{label} cannot be earlier than year {min_year}.")
    if not allow_future and parsed > date.today():
        raise ValidationError(field, f"{label} cannot be in the future.")
    return parsed.isoformat()


def validate_notes(raw: str | None, *, max_len: int = 300, field: str = "notes") -> str:
    value = (raw or "").strip()
    if len(value) > max_len:
        raise ValidationError(field, f"Notes must be {max_len} characters or fewer.")
    return value


def parse_positive_int(raw: str | int | None, default: int = 1, max_value: int = 10000) -> int:
    try:
        val = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    if val < 1:
        return default
    return min(val, max_value)


def normalize_sort(
    sort_by: str | None,
    sort_dir: str | None,
    allowed_map: dict[str, str],
    default_key: str,
    default_dir: str = "asc",
) -> tuple[str, str, str]:
    """Validate sort key/direction against a strict whitelist.

    Returns (safe_key, safe_direction, safe_sql_column).
    """
    key = (sort_by or default_key).strip().lower()
    if key not in allowed_map:
        key = default_key
    direction = (sort_dir or default_dir).strip().lower()
    if direction not in {"asc", "desc"}:
        direction = default_dir
    return key, direction, allowed_map[key]
