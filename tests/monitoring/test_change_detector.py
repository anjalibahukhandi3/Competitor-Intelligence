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
from src.domains.snapshots.change_detector import DIFF_PROMPT_LIMIT, ChangeDetector
from src.domains.snapshots.page_diff import diff_lines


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
        """diff_lines finds nothing when old and new are identical."""
        text = "line one\nline two\n"
        assert diff_lines(text, text) == ([], [])

    def test_diff_lines_and_format_show_added_and_removed_lines(self) -> None:
        """Added and removed lines are found and labelled for the prompt."""
        added, removed = diff_lines(
            "line one\nline two\n", "line one\nline three\n"
        )
        diff = ChangeDetector._format_diff("homepage", added, removed)

        assert "ADDED:\n+ line three" in diff
        assert "REMOVED:\n- line two" in diff

    async def test_a_change_the_ai_files_nowhere_is_kept(self, mock_gemini: AsyncMock) -> None:
        """Without a category from the AI, the page decides."""
        mock_gemini.extract_structured.return_value.categories = []
        events = await self._make_detector(mock_gemini).detect_changes(
            competitor_id=COMPETITOR_ID,
            previous_snapshot=_make_snapshot("a", homepage="Old", pricing="Same"),
            new_snapshot=_make_snapshot("b", homepage="New", pricing="Same"),
        )
        assert [event.category for event in events] == ["Homepage"]

    async def test_a_new_price_is_always_filed_under_pricing(self, mock_gemini: AsyncMock) -> None:
        """The alert rule "prices" goes by the category, and the AI may choose another."""
        mock_gemini.extract_structured.return_value.categories = ["Features", "Features"]
        events = await self._make_detector(mock_gemini).detect_changes(
            competitor_id=COMPETITOR_ID,
            previous_snapshot=_make_snapshot("a", pricing="Pro $49"),
            new_snapshot=_make_snapshot("b", pricing="Pro $99"),
        )
        assert [event.category for event in events] == ["Features", "Pricing"]

    @pytest.mark.parametrize("long_line", [False, True])
    async def test_prices_reach_the_ai_in_a_very_large_edit(
        self, mock_gemini: AsyncMock, long_line: bool
    ) -> None:
        old = "\n".join(f"- feature number {i} of the long list" for i in range(300))
        padding = "words " * 2000 if long_line else ""
        await self._make_detector(mock_gemini).detect_changes(
            competitor_id=COMPETITOR_ID,
            previous_snapshot=_make_snapshot("a", pricing=f"{old}\n{padding}Pro $49/mo"),
            new_snapshot=_make_snapshot("b", pricing=f"{old.title()}\n{padding}Pro $99/mo"),
        )
        prompt = mock_gemini.extract_structured.await_args.kwargs["prompt"]
        assert "$49/mo" in prompt and "$99/mo" in prompt
        assert len(prompt) < DIFF_PROMPT_LIMIT + 500


PLANS = "# Pricing\n## Starter\n$49\n## Pro\n$49\n## Business\n$99"


@pytest.mark.parametrize(
    ("old", "new", "added", "removed"),
    [
        # Both prices are elsewhere on the page too.
        (PLANS, PLANS.replace("Pro\n$49", "Pro\n$99"), ["Pro: $99"], ["Pro: $49"]),
        ("Pro\n₹499\nTeam\n₹999\nOld\n₹999", "Pro\n₹999\nTeam\n₹999\nOld\n₹499",
         ["Pro: ₹999", "Old: ₹499"], ["Pro: ₹499", "Old: ₹999"]),
        ("## Card\nLate fee\n2%\nCash\n3%", "## Card\nLate fee\n3%\nCash\n3%",
         ["Card > Late fee: 3%"], ["Card > Late fee: 2%"]),
        # A renamed plan does not hide its new price.
        (PLANS, PLANS.replace("## Pro\n$49", "## Pro plan\n$99"),
         ["## Pro plan", "Pro plan: $99"], ["## Pro", "Pro: $49"]),
        # A feature moves to a dearer plan.
        ("## Free\n- SSO\n- Chat\n## Pro\n- Priority", "## Free\n- Chat\n## Pro\n- SSO\n- Priority",
         ["- SSO"], ["- SSO"]),
    ],
)
def test_a_moved_price_or_feature_is_a_change(old, new, added, removed) -> None:
    assert diff_lines(old, new) == (added, removed)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # Plans, quotes and menus in another order
        (PLANS, "# Pricing\n## Business\n$99\n## Starter\n$49\n## Pro\n$49"),
        ("## Customers\nGreat app\nSaved us hours", "## Customers\nSaved us hours\nGreat app"),
        ("## A\n- [Home](/)\n## B\ntext", "## A\n## B\n- [Home](/)\ntext"),
        ("Pro\n\n$49", "Pro\n$49\n"),
    ],
)
def test_the_same_content_in_another_order_is_not_a_change(old, new) -> None:
    assert diff_lines(old, new) == ([], [])


def test_renaming_a_section_does_not_repeat_its_prices() -> None:
    old = "## Plans 2026\nPro\n$49\nTeam\n$99"
    assert diff_lines(old, old.replace("2026", "2027")) == (["## Plans 2027"], ["## Plans 2026"])
