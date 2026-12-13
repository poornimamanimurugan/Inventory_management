"""Input validation helpers shared by the CLI and the web UI.

Each function either returns a cleaned/normalised value or raises
ValidationError with a user-friendly message.
"""

import re
from utils.exceptions import ValidationError


def required_text(value, field_name, max_length=120):
    """Require a non-empty string and enforce a maximum length."""
    value = str(value).strip()
    if not value:
        raise ValidationError(f"{field_name} is required.")
    if len(value) > max_length:
        raise ValidationError(f"{field_name} must be {max_length} characters or fewer.")
    return value


def positive_int(value, field_name="Quantity", allow_zero=False):
    """Parse an integer that must be > 0 (or >= 0 when allow_zero is True)."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a whole number.")
    minimum = 0 if allow_zero else 1
    if number < minimum:
        raise ValidationError(f"{field_name} must be {'zero or greater' if allow_zero else 'greater than zero'}.")
    return number


def non_negative_money(value, field_name="Price"):
    """Parse a money amount, round to 2 decimals, and reject negatives."""
    try:
        amount = round(float(value), 2)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a valid number.")
    if amount < 0:
        raise ValidationError(f"{field_name} cannot be negative.")
    return amount


def optional_email(value):
    """Return a trimmed email address, or None. Validates format when present."""
    value = str(value or "").strip()
    if value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise ValidationError("Enter a valid email address.")
    return value or None


def valid_role(role):
    """Normalise and validate a role name; only 'admin' and 'staff' are allowed."""
    role = str(role).strip().lower()
    if role not in ("admin", "staff"):
        raise ValidationError("Role must be 'admin' or 'staff'.")
    return role
