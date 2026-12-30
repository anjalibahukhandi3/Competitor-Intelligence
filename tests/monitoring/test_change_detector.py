"""Unit tests for ChangeDetector — diffing, Gemini categorization, and change events.

Design
------
- GeminiClient is fully mocked with AsyncMock.
- Tests validate: diff computation, change event creation,
  handling of no-diff scenario, and Gemini failure fallback.
"""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.domains.snapshots.schemas import DetectedChangeAnalysis
from src.domains.snapshots.change_detector import ChangeDetector


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

COMPETITOR_ID = "comp-test-uuid-001"


def _make_snapshot(
    snapshot_id: str,
    homepage: str = "",
    pricing: str = "",
) -> MagicMock:
    s = MagicMock()
    s.id = snapshot_id
    s.competitor_id = COMPETITOR_ID
    s.homepage_content = homepage
    s.pricing_content = pricing
    s.source_url = "https://acmecorp.example.com"
    s.pages = None
    s.created_at = datetime(2026, 7, 30, tzinfo=timezone.utc)
    return s


def _make_gemini_analysis(
    categories: list[str] | None = None,
    impact: str = "Medium",
) -> DetectedChangeAnalysis:
    return DetectedChangeAnalysis(
        categories=categories or ["Pricing"],
        summary="Competitor lowered Pro plan price from $49 to $29/month.",
        added_highlights="• Pro: $29/month (was $49)",
        removed_highlights="• Pro: $49/month",
        impact_score=impact,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestChangeDetector:
    """Tests for ChangeDetector with mocked Gemini and repository."""

    def _make_detector(self, gemini: AsyncMock) -> ChangeDetector:
        return ChangeDetector(gemini_client=gemini)

    @pytest.fixture
    def mock_gemini(self) -> AsyncMock:
        mock = AsyncMock()
        mock.extract_structured.return_value = _make_gemini_analysis(
            categories=["Pricing"], impact="High"
        )
        return mock

    async def test_detect_changes_creates_events_for_each_category(
        self,
        mock_gemini: AsyncMock,
    ) -> None:
        """ChangeDetector creates one ChangeEvent per detected category."""
        # Two categories returned by Gemini
        mock_gemini.extract_structured.return_value = _make_gemini_analysis(
            categories=["Pricing", "Features"], impact="High"
        )

        prev = _make_snapshot("snap-prev", homepage="Old homepage", pricing="Old pricing")
        new = _make_snapshot("snap-new", homepage="New homepage v2", pricing="New pricing v2 $29")

        detector = self._make_detector(mock_gemini)
        events = await detector.detect_changes(
            competitor_id=COMPETITOR_ID,
            previous_snapshot=prev,
            new_snapshot=new,
        )

        assert len(events) == 2
        categories = {e.category for e in events}
        assert categories == {"Pricing", "Features"}

    async def test_detect_changes_returns_empty_when_no_diff(
        self,
        mock_gemini: AsyncMock,
    ) -> None:
        """ChangeDetector returns [] and does NOT call Gemini when content is identical."""
        identical_content = "# Page\nNo changes at all."
        prev = _make_snapshot("snap-prev", homepage=identical_content, pricing=identical_content)
        new = _make_snapshot("snap-new", homepage=identical_content, pricing=identical_content)

        detector = self._make_detector(mock_gemini)
        events = await detector.detect_changes(
            competitor_id=COMPETITOR_ID,
            previous_snapshot=prev,
            new_snapshot=new,
        )

        assert events == []
        mock_gemini.extract_structured.assert_not_awaited()

    async def test_detect_changes_keeps_the_change_when_gemini_fails(
        self,
        mock_gemini: AsyncMock,
    ) -> None:
        """Without an AI summary, each changed page is still recorded with its raw text."""
        mock_gemini.extract_structured.side_effect = Exception("Gemini API error")

        prev = _make_snapshot("snap-prev", homepage="Old page", pricing="Old pricing")
        new = _make_snapshot("snap-new", homepage="Completely new page", pricing="New pricing tiers")

        detector = self._make_detector(mock_gemini)
        events = await detector.detect_changes(
            competitor_id=COMPETITOR_ID,
            previous_snapshot=prev,
            new_snapshot=new,
        )

        by_category = {event.category: event for event in events}
        assert set(by_category) == {"Homepage", "Pricing"}
        assert by_category["Pricing"].added_content == "New pricing tiers"
        assert by_category["Pricing"].removed_content == "Old pricing"
        assert "No AI summary" in by_category["Pricing"].summary

    async def test_detect_changes_ignores_a_page_read_for_the_first_time(
        self, mock_gemini: AsyncMock
    ) -> None:
        """A page with no earlier content has nothing to be compared with."""
        prev = _make_snapshot("snap-prev", homepage="Same")
        prev.pricing_content = None
        new = _make_snapshot("snap-new", homepage="Same", pricing="Pro: $29")

        events = await self._make_detector(mock_gemini).detect_changes(
            competitor_id=COMPETITOR_ID, previous_snapshot=prev, new_snapshot=new
        )

        assert events == []
        mock_gemini.extract_structured.assert_not_awaited()

    async def test_detect_changes_sets_impact_score_from_gemini(
        self,
        mock_gemini: AsyncMock,
    ) -> None:
        """ChangeEvent.impact_score matches the value returned by Gemini."""
        mock_gemini.extract_structured.return_value = _make_gemini_analysis(
            categories=["Pricing"], impact="High"
        )

        prev = _make_snapshot("snap-prev", homepage="Old content", pricing="Old pricing")
        new = _make_snapshot("snap-new", homepage="New content", pricing="New pricing $19")

        detector = self._make_detector(mock_gemini)
        events = await detector.detect_changes(
            competitor_id=COMPETITOR_ID,
            previous_snapshot=prev,
            new_snapshot=new,
        )

        assert len(events) == 1
        assert events[0].impact_score == "High"
        assert events[0].competitor_id == COMPETITOR_ID
        assert events[0].snapshot_id == "snap-new"

    def test_diff_lines_returns_nothing_for_identical_content(self) -> None:
        """_diff_lines finds nothing when old and new are identical."""
        text = "line one\nline two\n"
        assert ChangeDetector._diff_lines(text, text) == ([], [])

    def test_diff_lines_and_format_show_added_and_removed_lines(self) -> None:
        """Added and removed lines are found and labelled for the prompt."""
        added, removed = ChangeDetector._diff_lines(
            "line one\nline two\n", "line one\nline three\n"
        )
        diff = ChangeDetector._format_diff("homepage", added, removed)

        assert "ADDED:\n+ line three" in diff
        assert "REMOVED:\n- line two" in diff
