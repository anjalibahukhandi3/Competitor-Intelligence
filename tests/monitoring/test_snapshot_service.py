"""Unit tests for SnapshotService — snapshot creation, hashing, and duplicate prevention.

Design
------
- All external clients (FirecrawlClient) are fully mocked with AsyncMock.
- All repositories are mocked with AsyncMock.
- No database or network calls are made.
- Tests run in milliseconds.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.ai.exceptions import AIConfigurationException, FirecrawlException, PageNotFoundException
from src.domains.competitors.watching import default_pages
from src.domains.snapshots.capture import SnapshotService


# ---------------------------------------------------------------------------
# Shared fixtures & helpers
# ---------------------------------------------------------------------------

COMPETITOR_ID = "comp-test-uuid-1234"
HOMEPAGE_MD = "# AcmeCorp\nWelcome to AcmeCorp. We provide the best solution."
PRICING_MD = "# Pricing\nPro: $29/month. Enterprise: $99/month."


def _make_hash(homepage: str, pricing: str) -> str:
    raw = (homepage + pricing).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _make_fake_competitor(competitor_id: str = COMPETITOR_ID) -> MagicMock:
    c = MagicMock()
    c.id = competitor_id
    c.website = "https://acmecorp.example.com"
    c.pages_to_watch = default_pages(c.website)
    c.user_id = "user-test-001"
    return c


def _make_fake_snapshot(
    snapshot_id: str = "snap-001",
    competitor_id: str = COMPETITOR_ID,
    homepage: str = HOMEPAGE_MD,
    pricing: str = PRICING_MD,
) -> MagicMock:
    s = MagicMock()
    s.id = snapshot_id
    s.competitor_id = competitor_id
    s.content_hash = _make_hash(homepage, pricing)
    s.homepage_content = homepage
    s.pricing_content = pricing
    s.source_url = "https://acmecorp.example.com"
    s.pages = None
    s.created_at = datetime(2026, 7, 30, 2, 0, 0, tzinfo=timezone.utc)
    return s


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestSnapshotService:
    """Tests for SnapshotService with fully mocked dependencies."""

    def _make_service(
        self,
        snapshot_repo: AsyncMock,
        competitor_repo: AsyncMock,
        firecrawl: AsyncMock,
    ) -> SnapshotService:
        service = SnapshotService(
            snapshot_repository=snapshot_repo,
            competitor_repository=competitor_repo,
            firecrawl_client=firecrawl,
        )
        return service

    @pytest.fixture(autouse=True)
    def no_address_lookup(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("src.domains.snapshots.capture.ensure_public_address", AsyncMock())

    @pytest.fixture
    def mock_firecrawl(self) -> AsyncMock:
        mock = AsyncMock()
        mock.scrape.side_effect = [
            {"markdown": HOMEPAGE_MD, "title": "AcmeCorp", "description": ""},
            {"markdown": PRICING_MD, "title": "Pricing", "description": ""},
        ]
        return mock

    @pytest.fixture
    def mock_snapshot_repo(self) -> AsyncMock:
        repo = AsyncMock()
        repo.get_latest_by_competitor.return_value = None  # first check by default
        return repo

    @pytest.fixture
    def mock_competitor_repo(self) -> AsyncMock:
        repo = AsyncMock()
        repo.get_by_id.return_value = _make_fake_competitor()
        return repo

    async def test_capture_snapshot_creates_new_when_no_duplicate(
        self,
        mock_firecrawl: AsyncMock,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """The first check captures a new snapshot with nothing to compare with."""
        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, mock_firecrawl)

        capture = await service.capture_snapshot(COMPETITOR_ID)
        snapshot = capture.snapshot

        assert capture.is_new is True
        assert snapshot.competitor_id == COMPETITOR_ID
        assert snapshot.content_hash == _make_hash(HOMEPAGE_MD, PRICING_MD)
        assert snapshot.homepage_content == HOMEPAGE_MD
        assert snapshot.pricing_content == PRICING_MD
        assert capture.previous is None

    async def test_capture_snapshot_skips_duplicate_when_hash_matches(
        self,
        mock_firecrawl: AsyncMock,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """A capture equal to the latest snapshot is not new."""
        existing = _make_fake_snapshot()
        mock_snapshot_repo.get_latest_by_competitor.return_value = existing

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, mock_firecrawl)
        capture = await service.capture_snapshot(COMPETITOR_ID)
        snapshot = capture.snapshot

        assert capture.is_new is False
        assert snapshot.id == "snap-001"

    async def test_capture_snapshot_raises_when_competitor_not_found(
        self,
        mock_firecrawl: AsyncMock,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """SnapshotService raises ValueError when competitor is not found."""
        mock_competitor_repo.get_by_id.return_value = None

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, mock_firecrawl)

        with pytest.raises(ValueError, match="Competitor not found"):
            await service.capture_snapshot("nonexistent-competitor")

    async def test_capture_snapshot_does_not_store_snapshot_when_all_crawls_fail(
        self,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """SnapshotService does not record an empty snapshot when both crawls fail."""
        failing_firecrawl = AsyncMock()
        failing_firecrawl.scrape.side_effect = Exception("Connection timeout")

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, failing_firecrawl)
        with pytest.raises(FirecrawlException, match="All competitor page crawls failed"):
            await service.capture_snapshot(COMPETITOR_ID)

    async def test_get_snapshot_returns_schema_when_found(
        self,
        mock_firecrawl: AsyncMock,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """get_snapshot returns a SnapshotResponse when the snapshot exists."""
        existing = _make_fake_snapshot()
        mock_snapshot_repo.get_by_id.return_value = existing

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, mock_firecrawl)
        result = await service.get_snapshot("snap-001", user_id="user-test-001")

        assert result.id == "snap-001"
        assert result.competitor_id == COMPETITOR_ID

    async def test_get_snapshot_raises_when_not_found(
        self,
        mock_firecrawl: AsyncMock,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """get_snapshot raises ValueError when snapshot is not found."""
        mock_snapshot_repo.get_by_id.return_value = None

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, mock_firecrawl)

        with pytest.raises(ValueError, match="Snapshot not found"):
            await service.get_snapshot("missing-id", user_id="user-test-001")

    async def test_content_hash_is_sha256_of_combined_content(
        self,
        mock_firecrawl: AsyncMock,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """Verifies that the content_hash on the created snapshot is the expected SHA256."""
        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, mock_firecrawl)
        snapshot = (await service.capture_snapshot(COMPETITOR_ID)).snapshot

        expected_hash = _make_hash(HOMEPAGE_MD, PRICING_MD)
        assert snapshot.content_hash == expected_hash
        assert len(snapshot.content_hash) == 64  # SHA256 hex = 64 chars

    async def test_capture_is_compared_with_latest_snapshot_only(
        self,
        mock_firecrawl: AsyncMock,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """Going back to older content is a change, whatever was stored before the latest."""
        latest = _make_fake_snapshot(pricing="Pro: $49/month.")
        mock_snapshot_repo.get_latest_by_competitor.return_value = latest

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, mock_firecrawl)
        capture = await service.capture_snapshot(COMPETITOR_ID)

        assert capture.is_new is True
        assert capture.previous is latest

    @pytest.mark.parametrize(
        "pricing_result",
        [
            Exception("Connection timeout"),
            FirecrawlException("No usable page content (origin status 503)"),
            {"markdown": "  "},
        ],
        ids=["crawl-error", "server-error", "blank"],
    )
    async def test_unreadable_page_keeps_last_known_content(
        self,
        pricing_result: Exception | dict,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """A page that could not be read is not reported as removed."""
        mock_snapshot_repo.get_latest_by_competitor.return_value = _make_fake_snapshot()
        firecrawl = AsyncMock()
        firecrawl.scrape.side_effect = [{"markdown": "# New homepage"}, pricing_result]

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, firecrawl)
        capture = await service.capture_snapshot(COMPETITOR_ID)

        assert capture.is_new is True
        assert capture.snapshot.homepage_content == "# New homepage"
        assert capture.snapshot.pricing_content == PRICING_MD

    async def test_missing_page_is_captured_as_a_change(
        self, mock_snapshot_repo: AsyncMock, mock_competitor_repo: AsyncMock
    ) -> None:
        """A 404 means the page is gone, which is a real change."""
        mock_snapshot_repo.get_latest_by_competitor.return_value = _make_fake_snapshot()
        firecrawl = AsyncMock()
        firecrawl.scrape.side_effect = [
            {"markdown": HOMEPAGE_MD},
            PageNotFoundException("Page does not exist"),
        ]

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, firecrawl)
        capture = await service.capture_snapshot(COMPETITOR_ID)

        assert capture.is_new is True
        assert capture.snapshot.pricing_content == ""

    @pytest.mark.parametrize("stored_address", ["https://old.example.com", None])
    async def test_incomparable_snapshot_starts_a_new_baseline(
        self,
        stored_address: str | None,
        mock_firecrawl: AsyncMock,
        mock_snapshot_repo: AsyncMock,
        mock_competitor_repo: AsyncMock,
    ) -> None:
        """Snapshots of another address, or with none, are never compared or carried over."""
        latest = _make_fake_snapshot()
        latest.source_url = stored_address
        mock_snapshot_repo.get_latest_by_competitor.return_value = latest

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, mock_firecrawl)
        capture = await service.capture_snapshot(COMPETITOR_ID)

        assert capture.is_new is True
        assert capture.previous is None
        assert capture.snapshot.source_url == "https://acmecorp.example.com"

    async def test_missing_api_key_is_reported_as_such(
        self, mock_snapshot_repo: AsyncMock, mock_competitor_repo: AsyncMock
    ) -> None:
        """A configuration problem is not hidden behind "crawl failed", which is retried."""
        firecrawl = AsyncMock()
        firecrawl.scrape.side_effect = AIConfigurationException("Firecrawl API key is not configured.")

        service = self._make_service(mock_snapshot_repo, mock_competitor_repo, firecrawl)
        with pytest.raises(AIConfigurationException):
            await service.capture_snapshot(COMPETITOR_ID)
