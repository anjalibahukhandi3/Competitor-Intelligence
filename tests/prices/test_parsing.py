"""Prices are read from text a site or the AI wrote, so many spellings must work."""

import pytest

from src.domains.prices.parsing import parse_price, read_plans


@pytest.mark.parametrize(
    ("text", "cycle", "expected"),
    [
        ("$29/mo", "monthly", (29.0, "USD")),
        ("$1,299.00 per month", "monthly", (1299.0, "USD")),
        ("$290/year", "annual", (24.17, "USD")),
        ("$12/mo billed annually", "annual", (12.0, "USD")),
        ("$8/user/mo", "annual", (8.0, "USD")),
        ("29,99 €", "monthly", (29.99, "EUR")),
        ("₹1,499 / month", "monthly", (1499.0, "INR")),
        ("₹1,00,000/yr", "annual", (8333.33, "INR")),
        ("Rs. 999", "monthly", (999.0, "INR")),
        ("Free 14-day trial, then $10/mo", "monthly", (10.0, "USD")),
        ("Free", "unknown", (0.0, None)),
        ("$0", "monthly", (0.0, "USD")),
        ("Contact us", "custom", (None, None)),
        ("$3 / 1M tokens", "unknown", (None, "USD")),
        ("$0.10 per GB", "unknown", (None, "USD")),
        ("$99", "one-time", (None, "USD")),
    ],
)
def test_parse_price(text, cycle, expected) -> None:
    assert parse_price(text, cycle) == expected


def test_monthly_and_yearly_prices_of_a_plan_stay_apart() -> None:
    plans = read_plans(
        [
            {"tier_name": "Pro", "price": "$15/mo", "billing_cycle": "monthly"},
            {"tier_name": "Pro", "price": "$12/mo", "billing_cycle": "annual"},
            {"tier_name": "pro", "price": "$99/mo", "billing_cycle": "monthly"},
            {"tier_name": "", "price": "$1"},
        ]
    )
    assert [(plan.name, plan.amount) for plan in plans] == [("Pro", 15.0), ("Pro (yearly)", 12.0)]
