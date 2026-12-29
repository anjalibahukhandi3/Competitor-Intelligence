"""A whole check with stand-ins for Firecrawl and Gemini, against the test database."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import update

from src.ai.exceptions import FirecrawlException
from src.ai.schemas import PricingAgentOutput, PricingTier
from src.database import async_session_maker
from src.domains.competitors.models import Competitor
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.snapshots import pictures
from src.domains.snapshots.schemas import DetectedChangeAnalysis
from src.jobs.tasks import _run_monitoring_pipeline
from tests.helpers import add_competitor, signed_in_client
from tests.monitoring.test_pictures import draw_page

pytestmark = pytest.mark.usefixtures("test_database")

SITE = "https://example.com"
CAREERS = {"url": f"{SITE}/jobs", "label": "Jobs", "kind": "careers"}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """The competitor's website, and what the services around it answered."""
    site = SimpleNamespace(
        text={SITE: "Welcome", f"{SITE}/pricing": "Team $20", f"{SITE}/jobs": "Two open roles"},
        picture=draw_page(), read=[], alerts=[], gemini_down=False,
    )

    async def scrape(self, url, retries=3, screenshot=False):
        site.read.append(url)
        if site.text.get(url) is None:
            raise FirecrawlException("No usable page content")
        return {"markdown": site.text[url], "screenshot": f"https://pictures.example/{len(site.read)}"}

    async def extract(self, prompt, schema_class, system_prompt="", retries=3):
        if site.gemini_down:
            raise RuntimeError("Gemini is down")
        if schema_class is DetectedChangeAnalysis:
            return DetectedChangeAnalysis(categories=["Pricing"], summary="Team costs more", impact_score="High")
        price = site.text[f"{SITE}/pricing"].removeprefix("Team ")
        return PricingAgentOutput(tiers=[PricingTier(tier_name="Team", price=f"{price}/mo")],
                                  has_free_tier=False, has_enterprise_tier=False, confidence=1)

    async def download(url):
        return site.picture

    monkeypatch.setattr(pictures, "PICTURE_DIR", tmp_path)
    monkeypatch.setattr(pictures, "download_picture", download)
    monkeypatch.setattr("src.ai.clients.firecrawl.FirecrawlClient.scrape", scrape)
    monkeypatch.setattr("src.ai.clients.gemini.GeminiClient.extract_structured", extract)
    monkeypatch.setattr("src.domains.snapshots.services.SnapshotService._validate_public_target", AsyncMock())
    monkeypatch.setattr("src.jobs.tasks.send_change_alerts_task.delay", site.alerts.append)
    return site


async def test_a_check_records_the_change_the_price_and_the_pictures(world) -> None:
    client, _ = await signed_in_client()
    rival = await add_competitor(client)
    first = await _run_monitoring_pipeline(rival["id"])
    assert (await _run_monitoring_pipeline(rival["id"]))["skipped"] is True
    assert world.alerts == []

    world.text[f"{SITE}/pricing"] = "Team $25"
    world.picture = draw_page(("$25", "$40", "$90"))
    second = await _run_monitoring_pipeline(rival["id"])
    assert world.alerts == [second["snapshot_id"]]

    (history,) = (await client.get("/prices")).json()["items"]
    assert [(m["kind"], m["before"], m["after"]) for m in history["moves"]] == [("raised", "$20/mo", "$25/mo")]

    compared = (await client.get(f"/snapshots/{second['snapshot_id']}/comparison")).json()
    pricing, homepage = compared["pages"]
    assert (pricing["label"], pricing["changed"], homepage["changed"]) == ("Pricing", True, False)
    assert pricing["before"] == {"snapshot_id": first["snapshot_id"], "page": 1}
    assert len(pricing["before_areas"]) == len(pricing["after_areas"]) == 1
    assert homepage["after_areas"] == []

    picture = f"/snapshots/{second['snapshot_id']}/pages/1/picture"
    response = await client.get(picture)
    assert (response.status_code, response.headers["content-type"]) == (200, "image/webp")
    assert (await client.get(picture.replace("pages/1", "pages/9"))).status_code == 404

    stranger, _ = await signed_in_client()
    assert (await stranger.get(picture)).status_code == 404
    assert (await stranger.get(f"/snapshots/{second['snapshot_id']}/comparison")).status_code == 404

    folder = pictures.PICTURE_DIR / rival["id"]
    assert len(list(folder.iterdir())) == 4
    assert (await client.delete(f"/competitors/{rival['id']}")).status_code == 200
    assert not folder.exists()


async def test_chosen_pages_are_checked_and_filed_by_kind(world) -> None:
    client, _ = await signed_in_client()
    rival = await add_competitor(client)
    pages = [*rival["watched_pages"][:1], CAREERS]
    saved = await client.patch(f"/competitors/{rival['id']}", json={"watched_pages": pages, "check_every_hours": 6})
    assert (saved.json()["watched_pages"], saved.json()["check_every_hours"]) == (pages, 6)

    await _run_monitoring_pipeline(rival["id"])
    assert world.read == [SITE, f"{SITE}/jobs"]

    world.text[f"{SITE}/jobs"] = None  # could not be read: not a change
    assert (await _run_monitoring_pipeline(rival["id"]))["skipped"] is True

    world.text[f"{SITE}/jobs"] = "Nine open roles"
    world.gemini_down = True
    result = await _run_monitoring_pipeline(rival["id"])
    (change,) = (await client.get("/changes")).json()["items"]
    assert (change["category"], change["added_content"], change["removed_content"]) == (
        "Hiring", "Nine open roles", "Two open roles",
    )
    snapshot = (await client.get(f"/snapshots/{result['snapshot_id']}")).json()
    assert [(p["label"], p["content"]) for p in snapshot["pages"]] == [
        ("Homepage", "Welcome"), ("Jobs", "Nine open roles"),
    ]


async def test_adding_a_page_is_not_a_change(world) -> None:
    client, _ = await signed_in_client()
    rival = await add_competitor(client)
    await _run_monitoring_pipeline(rival["id"])
    await client.patch(f"/competitors/{rival['id']}", json={"watched_pages": [*rival["watched_pages"], CAREERS]})
    assert (await _run_monitoring_pipeline(rival["id"]))["change_count"] == 0


async def test_prices_are_read_later_when_the_ai_was_down(world) -> None:
    client, _ = await signed_in_client()
    rival = await add_competitor(client)
    world.gemini_down = True
    await _run_monitoring_pipeline(rival["id"])
    assert (await client.get("/prices")).json()["items"][0]["plans"] == []

    world.gemini_down = False
    assert (await _run_monitoring_pipeline(rival["id"]))["skipped"] is True
    assert (await client.get("/prices")).json()["items"][0]["plans"][0]["current_price"] == "$20/mo"


async def test_page_choices_are_validated_and_follow_the_website() -> None:
    client, _ = await signed_in_client()
    rival = await add_competitor(client)
    url = f"/competitors/{rival['id']}"
    homepage, pricing = rival["watched_pages"]
    for pages in (
        [], [homepage, homepage], [pricing, {**pricing, "url": f"{SITE}/plans"}],
        [{**CAREERS, "url": "javascript:alert(1)"}], [{**CAREERS, "kind": "other"}],
        [{**CAREERS, "url": f"{SITE}/{i}"} for i in range(9)],
    ):
        assert (await client.patch(url, json={"watched_pages": pages})).status_code == 422, pages
    assert (await client.patch(url, json={"check_every_hours": 1})).status_code == 422

    elsewhere = {**CAREERS, "url": "https://boards.example.org/orbitdesk"}
    await client.patch(url, json={"watched_pages": [homepage, CAREERS, elsewhere]})
    moved = (await client.patch(url, json={"website": "https://example.org"})).json()
    assert [page["url"] for page in moved["watched_pages"]] == [
        "https://example.org", "https://example.org/jobs", "https://boards.example.org/orbitdesk",
    ]
    reset = (await client.patch(url, json={"watched_pages": None})).json()
    assert [page["url"] for page in reset["watched_pages"]] == ["https://example.org", "https://example.org/pricing"]


async def test_each_competitor_is_due_after_its_own_interval() -> None:
    client, _ = await signed_in_client()
    now = datetime.now(timezone.utc)
    cases = {  # name: (hours between checks, hours since the last one, active)
        "new": (24, None, True), "daily, 25h ago": (24, 25, True), "daily, 23h45 ago": (24, 23.75, True),
        "daily, 7h ago": (24, 7, True), "6-hourly, 7h ago": (6, 7, True), "paused": (6, 7, False),
    }
    ids = {}
    for name, (every, ago, active) in cases.items():
        ids[(await add_competitor(client, name))["id"]] = name
    async with async_session_maker() as session:
        for competitor_id, name in ids.items():
            every, ago, active = cases[name]
            await session.execute(update(Competitor).where(Competitor.id == competitor_id).values(
                check_every_hours=every, is_active=active,
                last_checked_at=now - timedelta(hours=ago) if ago else None,
            ))
        await session.commit()
        due = {ids[c.id] for c in await CompetitorRepository(session).get_due_for_check(now) if c.id in ids}
    assert due == {"new", "daily, 25h ago", "daily, 23h45 ago", "6-hourly, 7h ago"}

    from src.jobs.tasks import _enqueue_due_checks
    with patch("src.jobs.tasks.run_competitor_monitoring_task.delay") as queue:
        await _enqueue_due_checks()
        queued = {ids.get(call.args[0]) for call in queue.call_args_list} - {None}
        assert queued == due
        queue.reset_mock()
        await _enqueue_due_checks()
        queue.assert_not_called()
