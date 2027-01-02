"""Ask domain — answers questions from the user's own saved records."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.ai.clients.gemini import GeminiClient
from src.ai.exceptions import AIConfigurationException, GeminiException
from src.core.usage import spend_allowance
from src.domains.alerts.services import describe_move
from src.domains.ask.schemas import AskRequest, AskResponse, AskSource, GroundedAnswer
from src.domains.comparison.services import report_findings
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.prices.repositories import PriceReadingRepository
from src.domains.prices.services import PriceHistoryService
from src.domains.reports.repositories import ReportRepository
from src.domains.snapshots.repositories import ChangeEventRepository
from src.exceptions import AppException

#: Someone is waiting for the answer, so give up sooner than a background job does.
ANSWER_TIMEOUT_SECONDS = 45.0
MAX_WAIT_SECONDS = 15.0
MAX_CHANGES = 200
MAX_PRICE_MOVES = 200
MAX_RECORD_LENGTH = 600

SYSTEM_PROMPT = (
    "You answer questions about competitors using only the numbered records you are given. "
    "Price records are exact; trust them over descriptions of changes. "
    "Name the companies, the amounts and the dates. "
    "If the records do not contain the answer, say so plainly and say what they do cover. "
    "Never guess and never use outside knowledge. Write plain sentences without markdown "
    "and do not mention record IDs in the answer."
)


class AskService:
    """Collects the records, asks the AI, and returns which records it used."""

    def __init__(
        self,
        competitor_repository: CompetitorRepository,
        reading_repository: PriceReadingRepository,
        change_event_repository: ChangeEventRepository,
        report_repository: ReportRepository,
        gemini_client: GeminiClient | None = None,
    ) -> None:
        self.competitor_repo = competitor_repository
        self.reading_repo = reading_repository
        self.event_repo = change_event_repository
        self.report_repo = report_repository
        self.gemini = gemini_client or GeminiClient(
            timeout=ANSWER_TIMEOUT_SECONDS, max_wait=MAX_WAIT_SECONDS, timeout_retries=0
        )

    async def ask(self, user_id: str, request: AskRequest) -> AskResponse:
        """Answers one question.

        Raises ``AppException`` with a message for the user when the AI is not
        set up or does not answer.
        """
        records = await self._collect(user_id)
        if not records:
            return AskResponse(
                answer="There is nothing saved yet. Check a competitor for changes or generate a report first.",
                sources=[],
            )
        await spend_allowance("questions", user_id)
        zone = timezone(timedelta(minutes=request.utc_offset_minutes))
        try:
            result = await self.gemini.generate_structured(
                prompt=self._prompt(request, records, zone),
                schema_class=GroundedAnswer,
                system_prompt=SYSTEM_PROMPT,
                retries=2,
            )
        except AIConfigurationException as exc:
            raise AppException("Questions need a Gemini key. Add GEMINI_API_KEY to .env.", 503) from exc
        except GeminiException as exc:
            raise AppException("The AI did not answer. Please try again in a moment.", 503) from exc

        used = dict.fromkeys(result.source_ids)
        return AskResponse(
            answer=result.answer.strip(), sources=[records[key] for key in used if key in records]
        )

    async def _collect(self, user_id: str) -> dict[str, AskSource]:
        """Returns the user's records by the ID used in the prompt, newest first per kind."""
        competitors = {c.id: c for c in await self.competitor_repo.get_by_user(user_id)}

        def name(competitor_id: str) -> str:
            competitor = competitors[competitor_id]
            return competitor.company_name + (" (the user's own company)" if competitor.is_own_company else "")

        histories = (
            await PriceHistoryService(self.reading_repo, self.competitor_repo).get_history(user_id)
        ).items
        moves = sorted(
            ((move, h.competitor_id) for h in histories for move in h.moves),
            key=lambda pair: pair[0].at,
            reverse=True,
        )
        records: dict[str, AskSource] = {}
        for index, (move, competitor_id) in enumerate(moves[:MAX_PRICE_MOVES], 1):
            records[f"P{index}"] = AskSource(
                kind="price", company_name=name(competitor_id), text=describe_move(move), at=move.at
            )
        for index, history in enumerate(histories, 1):
            current = [f"{p.name}: {p.current_price}" for p in history.plans if p.current_price]
            if current and history.last_read_at:
                records[f"N{index}"] = AskSource(
                    kind="prices_now", company_name=name(history.competitor_id),
                    text="Current plans: " + "; ".join(current), at=history.last_read_at,
                )
        events = await self.event_repo.get_recent_for_user(user_id, limit=MAX_CHANGES)
        for index, event in enumerate(events, 1):
            records[f"C{index}"] = AskSource(
                kind="change", company_name=name(event.competitor_id),
                text=f"{event.category} change, {(event.impact_score or 'Medium').lower()} impact: {event.summary}",
                at=event.created_at,
            )
        reports = await self.report_repo.get_latest_completed_by_user(user_id)
        for index, (competitor_id, report) in enumerate(reports.items(), 1):
            hiring = report_findings(report).get("hiring") or {}
            facts = [f"Report summary: {report.summary}"]
            if hiring.get("total_open_roles") is not None:
                departments = ", ".join(hiring.get("top_departments") or []) or "unknown"
                # Said first: a long summary may be cut off.
                facts.insert(0, f"Open jobs: {hiring['total_open_roles']}, mostly in {departments}.")
            records[f"R{index}"] = AskSource(
                kind="report", company_name=name(competitor_id), text=" ".join(facts), at=report.created_at
            )
        return records

    @staticmethod
    def _prompt(request: AskRequest, records: dict[str, AskSource], zone: timezone) -> str:
        def shorten(text: str) -> str:
            text = " ".join(text.split())
            return text if len(text) <= MAX_RECORD_LENGTH else text[: MAX_RECORD_LENGTH - 1] + "…"

        lines = [
            f"[{key}] {record.at.astimezone(zone):%Y-%m-%d} | {record.company_name} | {shorten(record.text)}"
            for key, record in records.items()
        ]
        earlier = [f"Q: {turn.question}\nA: {turn.answer}" for turn in request.earlier]
        return "\n\n".join(
            [
                f"Today is {datetime.now(zone):%A, %Y-%m-%d}.",
                "Records from the user's saved data (P = price move, N = current prices, "
                "C = change on a website, R = latest report):\n" + "\n".join(lines),
                *(["Earlier in this conversation:\n" + "\n".join(earlier)] if earlier else []),
                f"Question: {request.question}",
            ]
        )
