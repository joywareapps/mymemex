"""Template filters for the web UI.

Amounts and dates are shown the way they are printed on the (German)
documents themselves — 1.284,00 € and 12.02.2025 — so a value on screen can be
matched against the paper at a glance.
"""

from __future__ import annotations

from ..services import categories

_SENDER_FIELDS = ("organization", "sender", "company", "issuer", "org")
_REFERENCE_FIELDS = ("reference", "reference_number", "policy_number", "invoice_number", "customer_number")
_SYMBOLS = {"EUR": "€", "USD": "$", "GBP": "£", "CHF": "CHF"}


def money(value: float | None, currency: str | None = "EUR") -> str:
    if value is None:
        return ""
    whole, frac = f"{abs(value):,.2f}".split(".")
    text = f"{'-' if value < 0 else ''}{whole.replace(',', '.')},{frac}"
    symbol = _SYMBOLS.get((currency or "EUR").upper(), (currency or "").upper())
    return f"{text} {symbol}"


def dmy(iso: str | None) -> str:
    """'2025-02-12' or '2025-02-12T10:00:00' → '12.02.2025'."""
    if not iso or len(iso) < 10:
        return iso or ""
    y, m, d = iso[:10].split("-")
    return f"{d}.{m}.{y}"


def field_label(name: str | None) -> str:
    """'einkommensteuer_festgesetzt' → 'Einkommensteuer festgesetzt'."""
    if not name:
        return ""
    text = name.replace("_", " ").strip()
    return text[:1].upper() + text[1:]


def sender(fields: list[dict] | None) -> str | None:
    for f in fields or []:
        if f.get("name", "").lower() in _SENDER_FIELDS and f.get("text"):
            return f["text"]
    return None


def amounts(fields: list[dict] | None, limit: int = 2) -> list[dict]:
    return [f for f in fields or [] if f.get("type") == "currency" and f.get("number") is not None][:limit]


def reference(fields: list[dict] | None) -> str | None:
    for f in fields or []:
        if f.get("name", "").lower() in _REFERENCE_FIELDS and f.get("text"):
            return f["text"]
    return None


def filesize(n: int | None) -> str:
    if not n:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f}\u00a0{unit}" if unit in ("B", "KB") else f"{n:.1f}\u00a0{unit}".replace(".", ",")
        n /= 1024
    return ""


def register(env) -> None:
    env.filters["filesize"] = filesize
    env.filters["money"] = money
    env.filters["dmy"] = dmy
    env.filters["field_label"] = field_label
    env.filters["sender"] = sender
    env.filters["amounts"] = amounts
    env.filters["reference"] = reference
    env.globals["category_group"] = categories.group_for
    env.globals["category_by_key"] = categories.group_by_key
