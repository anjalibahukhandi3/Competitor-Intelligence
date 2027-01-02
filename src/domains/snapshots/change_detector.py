"""Finds what changed between two checks and has the AI describe it."""

from __future__ import annotations

import uuid

import structlog

from src.ai.clients.gemini import GeminiClient
from src.domains.snapshots.models import ChangeEvent, CompetitorSnapshot
from src.domains.snapshots.page_diff import diff_lines, has_price, pick_lines, shorten_line
from src.domains.snapshots.pages import CapturedPage, pages_of
from src.domains.snapshots.schemas import DetectedChangeAnalysis

logger = structlog.get_logger(__name__)

#: Characters of changed text sent to the AI for one check.
DIFF_PROMPT_LIMIT = 8000
#: Added and removed lines sent for one page, each.
MAX_DIFF_LINES = 100


class ChangeDetector:
    """Diffs two consecutive competitor snapshots and describes what changed.

    Uses a line-diff (``page_diff``) to find added/removed content, then invokes
    GeminiClient to classify changes and assess business impact.

    Change categories: Pricing | Features | Homepage | Hiring | Marketing |
                       Product | Documentation
    """

    def __init__(self, gemini_client: GeminiClient | None = None) -> None:
        self.gemini = gemini_client or GeminiClient()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def detect_changes(
        self,
        competitor_id: str,
        previous_snapshot: CompetitorSnapshot,
        new_snapshot: CompetitorSnapshot,
    ) -> list[ChangeEvent]:
        """Diffs the two snapshots and returns the change events, not yet saved.

        If Gemini cannot classify the diff, one event per changed page is
        returned with the raw text, so a change is never lost.
        """
        log = logger.bind(
            competitor_id=competitor_id,
            prev_id=previous_snapshot.id,
            new_id=new_snapshot.id,
        )

        known = {page.url: page.content for page in pages_of(previous_snapshot)}
        diffs: list[tuple[CapturedPage, list[str], list[str]]] = []
        for page in pages_of(new_snapshot):
            old = known.get(page.url)
            # None means the page has never been read, so there is nothing to compare.
            if old is None or page.content is None:
                continue
            added, removed = diff_lines(old, page.content)
            if added or removed:
                diffs.append((page, added, removed))

        if not diffs:
            log.info("No textual diff detected between snapshots")
            return []

        analysis = await self._classify_with_gemini(
            competitor_id=competitor_id,
            # Every page gets an equal share, so a long one cannot push out the rest.
            diff_text="\n\n".join(
                self._format_diff(page.label, added, removed, DIFF_PROMPT_LIMIT // len(diffs))
                for page, added, removed in diffs
            ),
        )
        if analysis is None:
            log.warning("Recording changes without an AI summary", pages=[page.url for page, _, _ in diffs])
            return [
                self._make_event(
                    new_snapshot,
                    category=page.category,
                    summary=f"The page “{page.label}” changed. No AI summary was available.",
                    added_content=self._excerpt(added),
                    removed_content=self._excerpt(removed),
                    impact_score="Medium",
                )
                for page, added, removed in diffs
            ]

        categories = list(dict.fromkeys(analysis.categories))
        # A new price is filed under Pricing whatever the AI calls it: the
        # filters and the alerts go by it.
        if "Pricing" not in categories and any(
            page.category == "Pricing" and any(map(has_price, added + removed))
            for page, added, removed in diffs
        ):
            categories.append("Pricing")
        if not categories:
            categories = list(dict.fromkeys(page.category for page, _, _ in diffs))

        log.info(
            "Changes classified",
            categories=categories,
            impact=analysis.impact_score,
        )
        return [
            self._make_event(
                new_snapshot,
                category=category,
                summary=analysis.summary,
                added_content=analysis.added_highlights,
                removed_content=analysis.removed_highlights,
                impact_score=analysis.impact_score,
            )
            for category in categories
        ]

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _make_event(snapshot: CompetitorSnapshot, **fields: str | None) -> ChangeEvent:
        return ChangeEvent(
            id=str(uuid.uuid4()),
            competitor_id=snapshot.competitor_id,
            snapshot_id=snapshot.id,
            **fields,
        )

    @staticmethod
    def _excerpt(lines: list[str], limit: int = 20) -> str | None:
        """Joins lines of a diff for display, noting how many were left out."""
        return "\n".join(pick_lines(lines, limit)) or None

    @staticmethod
    def _format_diff(label: str, added: list[str], removed: list[str], limit: int = DIFF_PROMPT_LIMIT) -> str:
        """Returns a compact diff for the prompt; unchanged lines are left out.

        Added and removed lines get half the room each, so that many new lines
        cannot push out what was there before.
        """
        sections = [(title, sign, lines) for title, sign, lines in
                    (("ADDED:", "+", added), ("REMOVED:", "-", removed)) if lines]
        parts = [f"=== {label.upper()} CHANGES ==="]
        room = (limit - 100 - len(label)) // max(len(sections), 1)
        for title, sign, lines in sections:
            parts.append(title)
            shortened = [shorten_line(line, room // 4) for line in lines]
            parts.extend(f"{sign} {line}" for line in pick_lines(shortened, MAX_DIFF_LINES, room))
        return "\n".join(parts)

    async def _classify_with_gemini(
        self,
        competitor_id: str,
        diff_text: str,
    ) -> DetectedChangeAnalysis | None:
        """Sends the diff to Gemini and parses the structured classification."""
        prompt = (
            f"A competitor's website has changed. Analyze the diff below and classify what changed.\n\n"
            f"Diff:\n{diff_text}\n\n"
            f"Identify: change categories, a concise human-readable summary, key additions, "
            f"key removals, and business impact level."
        )
        system_prompt = (
            "You are a competitive intelligence analyst. "
            "Examine website content diffs and classify what changed, summarize the business implications, "
            "and rate the impact on a competitor's strategic position."
        )
        try:
            return await self.gemini.extract_structured(
                prompt=prompt,
                schema_class=DetectedChangeAnalysis,
                system_prompt=system_prompt,
            )
        except Exception as exc:
            logger.warning("Gemini change classification failed", error=str(exc))
            return None
