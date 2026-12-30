"""Reading Apple's review feed and weighing promises."""

import httpx
import pytest

from src.domains.promises import app_store
from src.domains.promises.app_store import AppAddress, AppStoreClient, Review, read_entries, without_contacts
from src.domains.promises.schemas import FoundClaim
from src.domains.promises.services import judge, weigh
from src.exceptions import AppException


def entry(number: int, stars: str | None = "1", text: str = "Slow") -> dict:
    found = {
        "id": {"label": str(number)},
        "author": {"name": {"label": "Secret Name"}},
        "title": {"label": "Title"},
        "content": {"label": text},
        "updated": {"label": "2026-12-01T10:00:00-07:00"},
    }
    return found | ({"im:rating": {"label": stars}} if stars else {})


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://apps.apple.com/in/app/paytm-upi/id473941634?mt=8", ("in", "473941634")),
        (" https://apps.apple.com/app/id473941634 ", ("us", "473941634")),
        ("https://apps.apple.com.evil.com/in/app/id473941634", None),
        ("http://apps.apple.com/in/app/id473941634", None),
        ("https://play.google.com/store/apps/details?id=x", None),
        ("https://apps.apple.com/in/developer/id473941634", None),
    ],
)
def test_only_app_store_addresses_are_accepted(url, expected) -> None:
    app = AppAddress.parse(url)
    assert (app and (app.country, app.app_id)) == expected


def test_feed_entries_are_read_without_names_and_contacts() -> None:
    body = {"feed": {"entry": [entry(1, None), entry(2, "5", "Call +91 98765 43210 or a.b@c.com, paid 1500")]}}
    (review,) = read_entries(body)
    assert (review.id, review.stars) == ("2", 5)
    assert review.text == "Title. Call [number] or [email], paid 1500"
    assert "Secret" not in repr(review)
    assert [r.id for r in read_entries({"feed": {"entry": entry(3)}})] == ["3"]
    assert read_entries({"feed": {}}) == read_entries([]) == []
    assert without_contacts("2026 and 100000") == "2026 and 100000"


def _answer_with(monkeypatch, answer) -> None:
    real = httpx.AsyncClient
    monkeypatch.setattr(
        app_store.httpx,
        "AsyncClient",
        lambda **options: real(transport=httpx.MockTransport(answer), **options),
    )


async def test_reads_until_the_reviews_repeat(monkeypatch) -> None:
    asked = []

    def answer(request):
        asked.append(request.url.path)
        if request.url.path == "/lookup":
            return httpx.Response(200, json={"results": [{"trackName": "Paytm", "averageUserRating": 4.61}]})
        return httpx.Response(200, json={"feed": {"entry": [entry(1), entry(2 if "page=1/" in str(request.url) else 3)]}})

    _answer_with(monkeypatch, answer)
    found = await AppStoreClient().read(AppAddress("in", "473941634"))
    assert (found.name, found.rating, [r.id for r in found.reviews]) == ("Paytm", 4.6, ["1", "2", "3"])
    assert asked[1] == "/in/rss/customerreviews/id=473941634/sortBy=mostRecent/page=1/json"
    assert len(asked) == 4


@pytest.mark.parametrize(
    ("status", "message"), [(200, "no written reviews"), (404, "did not return the reviews")]
)
async def test_missing_reviews_are_explained(monkeypatch, status, message) -> None:
    _answer_with(monkeypatch, lambda request: httpx.Response(status, json={"feed": {}}))
    with pytest.raises(AppException, match=message):
        await AppStoreClient().read(AppAddress("in", "473941634"))


@pytest.mark.parametrize(
    ("supporting", "against", "verdict"),
    [(2, 0, "not_enough_reviews"), (3, 7, "broken"), (7, 3, "kept"), (4, 6, "mixed"), (0, 3, "broken")],
)
def test_verdicts(supporting, against, verdict) -> None:
    assert judge(supporting, against) == verdict


def test_the_code_counts_and_shows_both_sides() -> None:
    reviews = [Review(str(n), 1, f"r{n}", None) for n in range(1, 9)]
    found = FoundClaim(claim="Fast", quote="Fast refunds", supporting=[2, 7, 99, 0], against=[1, 3, 3, 4, 5, 7])
    result = weigh(found, reviews, "https://a.com")
    assert (result.supporting, result.against, result.verdict) == (1, 4, "broken")
    assert [(r.id, r.agrees) for r in result.reviews] == [("1", False), ("3", False), ("2", True)]
