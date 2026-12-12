"""Convert one CSV field at a time, without coercing invalid values to defaults."""

import re
from datetime import date
from decimal import Decimal


def positive_integer(value: str, limit: int = 2**63 - 1) -> int:
    if not re.fullmatch(r"[0-9]{1,19}", value) or not 0 < int(value) <= limit:
        raise ValueError("expected positive integer in range")
    return int(value)


def convert(field: str, value: str):
    value = value.strip()
    if not value:
        raise ValueError("required")
    if field.endswith("_id"):
        return positive_integer(value)
    if field == "quantity":
        return positive_integer(value, 2**31 - 1)
    if field == "unit_price":
        if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", value):
            raise ValueError("expected non-negative price with up to two decimals")
        return Decimal(value)
    if field in ("order_date", "created_at", "event_date", "refund_date", "effective_date"):
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("expected YYYY-MM-DD")
        return date.fromisoformat(value)
    if field == "email":
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("invalid email format")
        return value.lower()
    if field == "order_status":
        if value.lower() not in {"completed", "cancelled"}:
            raise ValueError("unknown status")
        return value.lower()
    text = " ".join(value.split())
    return text.title() if field == "category" else text
