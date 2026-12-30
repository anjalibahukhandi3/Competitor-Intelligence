"""A figure is only shown when the page proves it."""

import pytest

from src.domains.evidence.quotes import PageText, figures_in
from src.domains.fees.schemas import FoundFee
from src.domains.fees.services import prove

PAGE = "Fees\n| Loan processing | Up to **6%** (min ₹99) + GST |\n| Late payment | Rs.1,500 |\nTransfers: no fee – ever\nZero joining &amp;amp; annual fee"
SOURCES = [("https://a.com/other", PageText("Nothing here")), ("https://a.com/fees", PageText(PAGE))]


@pytest.mark.parametrize(
    ("quote", "figures"),
    [
        ("Up to 6% (min ₹99)", {6, 99}),
        ("Rs.1,500 or Rs. 1,50,000.50", {1500, 150000.5}),
        ("2-6%, .5% and 0.75 %", {2, 6, 0.5, 0.75}),
        ("₹1.5 lakh and 2 crore, 3k", {1.5, 150000, 2, 2e7, 3, 3000}),
        ("No processing fee", {0}),
        ("5 credits", {5}),
        ("₹5 per ₹1,000 deposited", {5, 1000, 0.5}),
        ("Rs. 2 for every Rs.100", {2, 100}),
        ("13p per SMS, 50 paise each", {13, 0.13, 50, 0.5}),
        ("5 pages", {5}),
    ],
)
def test_figures_are_read_from_the_quote(quote, figures) -> None:
    assert figures_in(quote) == figures


def fee(**changes) -> FoundFee:
    values = {
        "product": "Loan", "use": "loan", "name": "Processing fee", "charge": "percent", "low": None, "high": 6,
        "minimum": 99, "currency": "inr", "tax_extra": True, "when": "always",
        "quote": "loan processing up to 6% (Min ₹99)", "page": 1,
    }
    return FoundFee(**{**values, **changes})


def test_a_proven_fee_gets_the_page_it_was_found_on() -> None:
    kept = prove(fee(), SOURCES)
    assert (kept.source_url, kept.currency, kept.high, kept.low) == ("https://a.com/fees", "INR", 6, None)


@pytest.mark.parametrize(
    "changes",
    [
        {"quote": "Processing costs 6% (min ₹99)"},
        {"high": 5},
        {"minimum": 100},
        {"high": None},
        {"low": 99, "high": 6},
        {"quote": "6%", "minimum": None},
    ],
    ids=["words not on page", "other figure", "other minimum", "no figure", "wrong order", "too short"],
)
def test_an_unproven_fee_is_left_out(changes) -> None:
    assert prove(fee(**changes), SOURCES) is None


def test_zero_fees_and_encoded_characters_are_kept() -> None:
    kept = prove(fee(name="Joining fee", charge="fixed", low=0, high=0, minimum=None, quote="Zero joining & annual fee"), SOURCES)
    assert (kept.low, kept.high, kept.currency) == (0, 0, "INR")


@pytest.mark.parametrize(
    ("quote", "values"),
    [
        ("A flat fee of 2.5% of the transfer amount (minimum ₹25) applies", {"low": 2.5, "high": 2.5, "minimum": 25}),
        ("interest will be charged at 42% per annum on all transactions", {"low": 42, "high": 42, "minimum": None}),
        ("₹500 or 30% of the overdue EMI (whichever is lower)", {"low": 500, "high": 500, "minimum": None}),
    ],
)
def test_real_fee_sentences(quote, values) -> None:
    assert prove(fee(quote=quote, **values), [("https://a.com", PageText(f"Processing {quote} y"))])


def test_only_up_to_and_from_leave_a_range_open() -> None:
    quote = "Bounce charge ₹500 or 30% of the overdue EMI (whichever is lower)"
    page = [("https://a.com", PageText(quote))]
    kept = prove(fee(name="Bounce charge", quote=quote, minimum=None, maximum=500, low=None, high=30), page)
    assert (kept.low, kept.high, kept.maximum) == (30, 30, 500)


def test_a_repeated_quote_must_stand_near_the_name_of_its_fee() -> None:
    page = [("https://a.com", PageText(
        "# Doorstep\n\n| Doorstep banking | No charges |\n| Locker rent | Ask us |\n"
        "## Statements\n| Printed copy | No charges |\n\nCheque book\nNo charges"
    ))]
    free = {"charge": "fixed", "low": 0, "high": 0, "minimum": None, "quote": "No charges"}
    assert prove(fee(name="Doorstep banking fee", **free), page)
    assert prove(fee(name="Cheque book", **free), page)
    assert prove(fee(name="Statements by post", **free), page)
    assert prove(fee(name="Locker rent", **free), page) is None
    assert prove(fee(name="Doorstep locker rent visit", **free), page) is None


def test_a_pure_percentage_has_no_currency() -> None:
    kept = prove(fee(minimum=None), SOURCES)
    assert kept.currency is None
