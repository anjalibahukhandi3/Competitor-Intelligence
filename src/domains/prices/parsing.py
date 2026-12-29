"""Turns prices as shown on a page ("$29/mo") into numbers that can be compared."""

from __future__ import annotations

import re
from dataclasses import dataclass

_CURRENCIES = {
    "US$": "USD", "$": "USD", "€": "EUR", "£": "GBP", "₹": "INR", "¥": "JPY",
    "USD": "USD", "EUR": "EUR", "GBP": "GBP", "INR": "INR", "RS.": "INR", "RS": "INR",
    "JPY": "JPY", "CAD": "CAD", "AUD": "AUD", "C$": "CAD", "A$": "AUD",
}
_SYMBOL = r"US\$|C\$|A\$|\$|€|£|₹|¥|\b(?:USD|EUR|GBP|INR|JPY|CAD|AUD|Rs\.?)(?![a-z])"
_NUMBER = r"\d+(?:[.,\s]\d{2,3})*(?:[.,]\d{1,2})?"
_BEFORE = re.compile(rf"({_SYMBOL})\s*({_NUMBER})", re.IGNORECASE)
_AFTER = re.compile(rf"({_NUMBER})\s*({_SYMBOL})", re.IGNORECASE)
_USAGE_UNIT = re.compile(
    r"^\s*(?:/|per\b|each\b)\s*(?:[\d.,]+\s*[km]?\b\s*)?(?:(?:million|thousand|input|output|api)\s+)*"
    r"(?:token|gb|tb|mb|request|call|credit|minute|min\b|hour|hr\b|day|week|transaction|"
    r"message|email|image|page|sms|event)",
    re.IGNORECASE,
)
_YEARLY = re.compile(r"(?:/|\bper\s+|\ba\s+)\s*(?:yr|year|annum)\b|\byearly\b|\bannually\b", re.IGNORECASE)
_MONTHLY = re.compile(r"(?:/|\bper\s+|\ba\s+)\s*(?:mo|month)\b|\bmonthly\b|/\s*[\w ]+/\s*mo", re.IGNORECASE)
_FREE = re.compile(r"\bfree\b", re.IGNORECASE)


@dataclass(frozen=True)
class PlanPrice:
    """One plan at one moment. ``amount`` is per month, or None when it has no such price."""

    key: str
    name: str
    price: str
    amount: float | None
    currency: str | None


def _to_number(text: str) -> float:
    text = re.sub(r"\s", "", text)
    decimals = re.search(r"[.,](\d{1,2})$", text)
    whole = text[: decimals.start()] if decimals else text
    number = float(re.sub(r"[.,]", "", whole))
    return number + (float(f"0.{decimals.group(1)}") if decimals else 0.0)


def parse_price(text: str, billing_cycle: str = "unknown") -> tuple[float | None, str | None]:
    """Returns the monthly amount and currency of a displayed price.

    Yearly prices are divided by twelve. Prices per token, request or other use,
    one-time prices and "Contact us" have no monthly amount.
    """
    match, symbol, number = _BEFORE.search(text), None, None
    if match:
        symbol, number = match.group(1), match.group(2)
    elif match := _AFTER.search(text):
        number, symbol = match.group(1), match.group(2)
    if match is None:
        return (0.0, None) if _FREE.search(text) else (None, None)

    currency = _CURRENCIES[symbol.upper()]
    if billing_cycle == "one-time" or _USAGE_UNIT.match(text[match.end():]):
        return None, currency
    amount = _to_number(number)
    says_monthly = bool(_MONTHLY.search(text))
    if not says_monthly and (_YEARLY.search(text) or billing_cycle == "annual"):
        amount /= 12
    return round(amount, 2), currency


def read_plans(tiers: list[dict]) -> list[PlanPrice]:
    """Reads stored tiers, keeping the first when a plan is listed twice."""
    plans: dict[str, PlanPrice] = {}
    for tier in tiers:
        name = " ".join(str(tier.get("tier_name") or "").split())
        if not name:
            continue
        price = str(tier.get("price") or "")
        cycle = tier.get("billing_cycle") or "unknown"
        if cycle == "annual" and not re.search(r"annual|year", name, re.IGNORECASE):
            name = f"{name} (yearly)"
        amount, currency = parse_price(price, cycle)
        key = name.casefold()
        plans.setdefault(key, PlanPrice(key, name, price, amount, currency))
    return list(plans.values())
