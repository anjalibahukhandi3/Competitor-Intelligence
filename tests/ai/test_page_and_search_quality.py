"""Faults first seen when a report was made with the real services."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import httpx
import pytest

from src.ai.agents.hiring import HiringAgent
from src.ai.agents.news import NewsAgent
from src.ai.agents.pricing import PricingAgent
from src.ai.agents.search_results import usable_results
from src.ai.clients.shared_pages import SharedPages
from src.ai.clients.tavily import TavilyClient
from src.ai.exceptions import FirecrawlException
from src.ai.schemas import (
    HiringAgentInput,
    HiringAgentOutput,
    NewsAgentInput,
    NewsAgentOutput,
    NewsItem,
    Charge,
    PricingAgentInput,
    PricingAgentOutput,
)
from src.ai.text import careers_link, is_same_site, linked_hosts, readable_text
from src.domains.competitors.watching import default_pages, pricing_url

SITE = "https://acme.com"
COMPANY = {"competitor_id": "c1", "competitor_name": "Acme", "competitor_url": SITE}


def test_link_addresses_are_dropped_and_their_texts_kept() -> None:
    page = (
        "# Pay\n\n[![Logo](https://cdn.acme.com/a_(1).png)\\\nHome](https://acme.com/home?x=1 \"Home\")\n\n\n\n"
        "- [Plans \\[new\\]](https://acme.com/plans)\n[](https://acme.com/top)\nPro costs $20 (yearly) [note]"
        "\nJoining &amp;amp; annual"
    )
    assert readable_text(page) == (
        "# Pay\n\nLogo\\\nHome\n\n- Plans \\[new\\]\n\nPro costs $20 (yearly) [note]\nJoining & annual"
    )
    assert linked_hosts(page) == ["cdn.acme.com", "acme.com"]


def test_long_pages_are_read_quickly() -> None:
    assert readable_text("[" * 60_000 + "](" * 60_000)


def test_only_real_subdomains_count_as_the_same_site() -> None:
    assert is_same_site("https://jobs.acme.com/1", "https://www.acme.com")
    assert not is_same_site("https://notacme.com", SITE)


def _pages(pages: dict[str, str]) -> SharedPages:
    async def scrape(url: str) -> dict[str, str]:
        if url not in pages:
            raise FirecrawlException("missing")
        return {"markdown": pages[url]}

    client = AsyncMock()
    client.scrape.side_effect = scrape
    return SharedPages(client)


@pytest.mark.parametrize(
    ("pages", "source"),
    [
        ({SITE: "Hi [a](https://x.com/1)", f"{SITE}/pricing": "Hi  [a](https://x.com/2)"}, SITE),
        ({SITE: "Hi", f"{SITE}/pricing": "Pro $20"}, f"{SITE}/pricing"),
        ({SITE: "Hi"}, SITE),
        ({f"{SITE}/pricing": "Pro $20"}, f"{SITE}/pricing"),
    ],
)
async def test_pricing_names_the_page_it_really_read(pages, source) -> None:
    gemini = AsyncMock()
    gemini.extract_structured.return_value = PricingAgentOutput(
        tiers=[], has_free_tier=False, has_enterprise_tier=False, confidence=0.5
    )
    result = await PricingAgent(_pages(pages), gemini).run(PricingAgentInput(**COMPANY))
    assert result.source_urls == [source]


async def test_charges_outside_the_plans_are_kept_when_the_page_proves_them() -> None:
    def charge(amount: str, quote: str) -> Charge:
        return Charge(name="Interest", amount=amount, quote=quote)

    gemini = AsyncMock()
    gemini.extract_structured.return_value = PricingAgentOutput(
        tiers=[], has_free_tier=True, has_enterprise_tier=False, confidence=0.5,
        other_charges=[
            charge("42% per annum", "charged at 42% per annum"),
            charge("40% per annum", "charged at 42% per annum"),
            charge("5%", "a fee of 5%"),
            charge("₹1,300", "Above ₹50,000: ₹1,300"),
        ],
    )
    result = await PricingAgent(AsyncMock(), gemini).extract("Acme", SITE, "Interest is charged at **42%** per annum\n| Above ₹50,000 | ₹1,300 |")
    assert [item.amount for item in result.other_charges] == ["42% per annum", "₹1,300"]


async def test_one_report_fetches_a_page_once() -> None:
    pages = _pages({SITE: "Hi"})
    assert await pages.scrape(SITE) == await pages.scrape(f"{SITE}/")
    assert pages._client.scrape.await_count == 1


async def test_news_asks_for_dated_recent_articles_and_lists_the_ones_used() -> None:
    tavily, gemini = AsyncMock(), AsyncMock()
    tavily.search.return_value = [{"url": f"https://n.com/{name}"} for name in ("1", "2", "other")]
    gemini.extract_structured.return_value = NewsAgentOutput(
        items=[
            NewsItem(headline="A", source="N", summary="A", url="https://n.com/1", other_urls=["https://n.com/2", "https://no.com"]),
            NewsItem(headline="A2", source="N", summary="A", url="https://n.com/other", event="Funding"),
            NewsItem(headline="A3", source="N", summary="A", url="https://n.com/other", event="funding "),
            NewsItem(headline="B", source="N", summary="B", url="https://made-up.com"),
        ],
        key_themes=[],
        confidence=0.5,
    )
    result = await NewsAgent(tavily, gemini).run(NewsAgentInput(**COMPANY))
    assert tavily.search.await_args.kwargs["topic"] == "news"
    assert [item.headline for item in result.items] == ["A", "A2", "B"]
    assert result.source_urls == ["https://n.com/1", "https://n.com/2", "https://n.com/other"]
    assert result.items[2].url is None


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("https://www.jobboard.com/acme", None),
        ("https://careers.acme.com", 75),
        ("https://jobs.lever.co/acme", 75),
    ],
)
async def test_job_boards_never_give_the_number_of_open_roles(source, expected) -> None:
    tavily, gemini = AsyncMock(), AsyncMock()
    tavily.search.return_value = [{"url": source}]
    gemini.extract_structured.return_value = HiringAgentOutput(
        source_urls=[source, "https://made-up.com"], postings=[], total_open_roles=75, top_departments=[], confidence=0.5
    )
    result = await HiringAgent(tavily, gemini).run(HiringAgentInput(**COMPANY))
    assert result.total_open_roles == expected
    assert result.source_urls == [source]


@pytest.mark.parametrize(
    ("links", "expected"),
    [
        ("[Careers](/careers) [Open positions](https://jobs.lever.co/acme)", "https://jobs.lever.co/acme"),
        ("[**Careers**](/careers \"Work here\")", f"{SITE}/careers"),
        ("[Jobs](https://in.linkedin.com/company/acme/jobs) [Join us](mailto:a@b.com) [Career advice](/blog)", None),
        ("[Save on fuel](/fuel) []( )", None),
    ],
)
def test_finds_the_jobs_page_a_homepage_links_to(links, expected) -> None:
    assert careers_link(links, SITE) == expected


async def test_openings_come_from_the_companys_own_page() -> None:
    jobs = "https://acme.hire.example/open"
    tavily, gemini = AsyncMock(), AsyncMock()
    tavily.search.return_value = []
    gemini.extract_structured.return_value = HiringAgentOutput(
        source_urls=[jobs], postings=[], total_open_roles=12, top_departments=[], confidence=0.5
    )
    pages = _pages({SITE: f"[Open positions]({jobs})", jobs: "12 open roles"})
    result = await HiringAgent(tavily, gemini, pages).run(HiringAgentInput(**COMPANY))
    assert "12 open roles" in gemini.extract_structured.await_args.kwargs["prompt"]
    assert (result.total_open_roles, result.source_urls) == (12, [jobs])


async def test_an_event_has_the_date_of_its_first_article() -> None:
    tavily, gemini = AsyncMock(), AsyncMock()
    tavily.search.return_value = [
        {"url": "https://n.com/late", "published_date": "Thu, 10 Dec 2026 08:00:00 GMT"},
        {"url": "https://n.com/first", "published_date": "2026-12-08"},
        {"url": "https://n.com/undated", "published_date": "soon"},
    ]
    gemini.extract_structured.return_value = NewsAgentOutput(
        items=[
            NewsItem(
                headline="A", source="N", summary="A", url="https://n.com/late",
                other_urls=["https://n.com/first", "https://n.com/undated"],
            )
        ],
        key_themes=[],
        confidence=0.5,
    )
    result = await NewsAgent(tavily, gemini).run(NewsAgentInput(**COMPANY))
    assert result.items[0].published_at.date().isoformat() == "2026-12-08"


async def test_search_sends_the_date_limit_only_when_asked(monkeypatch) -> None:
    requests = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"results": [{"url": "u", "published_date": None}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(
        "src.ai.clients.tavily.httpx.AsyncClient",
        lambda **options: real(transport=httpx.MockTransport(answer), **options),
    )
    client = TavilyClient(api_key="key")
    assert (await client.search("a", days=30, topic="news"))[0]["published_date"] == ""
    await client.search("b")

    news, general = (json.loads(request.content) for request in requests)
    oldest = datetime.now(timezone.utc).date() - timedelta(days=30)
    assert (news["topic"], news["start_date"]) == ("news", oldest.isoformat())
    assert general["topic"] == "general" and "start_date" not in general
    assert "api_key" not in news and requests[0].headers["Authorization"] == "Bearer key"


@pytest.mark.parametrize(
    ("address", "usable"),
    [
        ("https://in.linkedin.com/posts/asha-rao_hiring-1", False),
        ("https://www.linkedin.com/in/asha-rao", False),
        ("https://www.linkedin.com/company/acme/jobs", True),
        ("https://www.youtube.com/watch?v=1", False),
        ("https://uk.investing.com/equities/acme", False),
        ("https://netflix.com/news/acme-quotes-new-price", True),
        ("https://news.com/topic/acme", False),
        ("https://news.com/tag/upi/", False),
        ("https://news.com/2026/acme-topics-explained", True),
        ("https://news.com/posts/acme", True),
    ],
)
def test_collections_and_personal_pages_are_not_sources(address, usable) -> None:
    assert bool(usable_results([{"url": address}])) is usable


def test_a_fees_page_is_read_before_the_guessed_pricing_address() -> None:
    pages = default_pages("https://acme.com")
    fees = {"url": "https://acme.com/faq", "label": "Fees", "kind": "fees"}
    own = {"url": "https://acme.com/plans", "label": "Plans", "kind": "pricing"}

    assert pricing_url(pages, "https://acme.com") == "https://acme.com/pricing"
    assert pricing_url([*pages, fees], "https://acme.com") == "https://acme.com/faq"
    assert pricing_url([own, fees], "https://acme.com") == "https://acme.com/plans"
