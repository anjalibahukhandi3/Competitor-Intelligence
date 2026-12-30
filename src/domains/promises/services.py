"""Promises domain — comparing a company's claims with its app reviews.

The AI finds the claims and says which reviews are about them. The counts and
the verdict are worked out here.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from datetime import datetime, timezone

import structlog

from src.ai.clients.firecrawl import FirecrawlClient
from src.ai.clients.gemini import GeminiClient
from src.ai.text import PAGE_TEXT_LIMIT, readable_text
from src.domains.competitors.models import Competitor
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.evidence.quotes import PageText
from src.domains.promises.app_store import AppAddress, AppStoreClient, Review
from src.domains.promises.repositories import PromiseCheckRepository
from src.domains.promises.schemas import (
    CompanyPromises,
    FoundClaim,
    FoundClaims,
    FoundMatch,
    PromiseResult,
    PromisesResponse,
    ReviewExcerpt,
    Verdict,
)
from src.domains.snapshots.services import SnapshotService
from src.exceptions import AppException

logger = structlog.get_logger(__name__)

MIN_REVIEWS_FOR_VERDICT = 3
CLEAR_SHARE = 0.7
MAX_EXCERPTS = 3
#: Characters of one review sent to the AI, and shown as an excerpt.
REVIEW_LIMIT = 1_000
EXCERPT_LIMIT = 400

SYSTEM_PROMPT = (
    "You compare a company's promises with reviews of its app. Copy, never count, and never use outside knowledge."
)


def judge(supporting: int, against: int) -> Verdict:
    """Turns the counts into a verdict."""
    total = supporting + against
    if total < MIN_REVIEWS_FOR_VERDICT:
        return "not_enough_reviews"
    if against / total >= CLEAR_SHARE:
        return "broken"
    if supporting / total >= CLEAR_SHARE:
        return "kept"
    return "mixed"


def excerpt(text: str, words: str) -> str:
    """Cuts a long review to the part around the words that matter."""
    if len(text) <= EXCERPT_LIMIT:
        return text
    pattern = r"\W+".join(map(re.escape, re.findall(r"\w+", words)))
    found = re.search(pattern, text, re.IGNORECASE) if pattern else None
    middle = (found.start() + found.end()) // 2 if found else 0
    start = min(max(0, middle - EXCERPT_LIMIT // 2), len(text) - EXCERPT_LIMIT)
    part = text[start : start + EXCERPT_LIMIT]
    if start:
        part = "…" + part.partition(" ")[2]
    if start + EXCERPT_LIMIT < len(text):
        part = part.rpartition(" ")[0] + "…"
    return part


def weigh(found: FoundClaim, reviews: Sequence[Review], source_url: str) -> PromiseResult:
    """Counts the matched reviews and picks a few to show."""
    matches: dict[int, FoundMatch] = {}
    supporting: set[int] = set()
    against: set[int] = set()
    for match in found.matches:
        number = match.review
        # A match counts only when the review really has the words it rests on.
        if 1 <= number <= len(reviews) and PageText(reviews[number - 1].text).contains(match.words):
            matches[number] = match
            (supporting if match.agrees else against).add(number)
    # A review on both sides settles nothing.
    supporting, against = supporting - against, against - supporting

    # Reviews come newest first. The larger side leads, the other gets one place.
    # Reviews that name a person are counted but never shown.
    larger, smaller = (
        [number for number in sorted(side) if not matches[number].names_person]
        for side in sorted((supporting, against), key=len, reverse=True)
    )
    shown = larger[: MAX_EXCERPTS - bool(smaller)]
    shown += smaller[: MAX_EXCERPTS - len(shown)]
    excerpts = []
    for number in shown:
        review = reviews[number - 1]
        text = excerpt(review.text, matches[number].words)
        excerpts.append(
            ReviewExcerpt(
                id=review.id, stars=review.stars, text=text, date=review.date, agrees=number in supporting
            )
        )
    return PromiseResult(
        id=hashlib.sha256(found.quote.casefold().encode()).hexdigest()[:12],
        claim=found.claim,
        quote=found.quote,
        source_url=source_url,
        verdict=judge(len(supporting), len(against)),
        supporting=len(supporting),
        against=len(against),
        reviews=excerpts,
    )


class PromiseService:
    """Lists promise checks and starts new ones."""

    def __init__(
        self, promise_repository: PromiseCheckRepository, competitor_repository: CompetitorRepository
    ) -> None:
        self.promise_repo = promise_repository
        self.competitor_repo = competitor_repository

    async def get_promises(self, user_id: str) -> PromisesResponse:
        """Returns one entry for each company the user follows."""
        checks = await self.promise_repo.get_by_user(user_id)
        items = []
        for competitor in await self.competitor_repo.get_by_user(user_id):
            values: dict = {
                "competitor_id": competitor.id,
                "company_name": competitor.company_name,
                "is_own_company": competitor.is_own_company,
            }
            if check := checks.get(competitor.id):
                status, error = check.visible_state()
                values |= {
                    "app_store_url": check.app_store_url,
                    "app_name": check.app_name,
                    "checked_at": check.checked_at,
                    "status": status,
                    "error": error,
                    "rating": check.rating,
                    "reviews_read": check.reviews_read,
                    "reviews_from": check.reviews_from,
                    "reviews_to": check.reviews_to,
                    "promises": check.promises or [],
                }
            items.append(CompanyPromises.model_validate(values))
        items.sort(key=lambda c: (not c.is_own_company, c.company_name.casefold()))
        return PromisesResponse(items=items, total=len(items))

    async def start_check(self, user_id: str, competitor_id: str, app_store_url: str | None) -> None:
        """Queues a check unless one is under way, and remembers the app's address."""
        competitor = await self.competitor_repo.get_by_id(competitor_id)
        if not competitor or competitor.user_id != user_id:
            raise ValueError("Competitor not found")

        from src.jobs.queue import enqueue, ensure_queue_available  # noqa: PLC0415
        from src.jobs.tasks import check_promises_task  # noqa: PLC0415

        check = await self.promise_repo.get(competitor_id)
        if app_store_url and app_store_url.strip():
            app = AppAddress.parse(app_store_url)
            if app is None:
                raise AppException(
                    "Use the app's App Store address, such as https://apps.apple.com/in/app/id473941634.",
                    code="BAD_APP_STORE_LINK",
                )
            if check and check.app_store_url != app.url and check.visible_state()[0] == "running":
                raise AppException(
                    "Wait until the current check is done before you change the app.", 409, code="CHECK_RUNNING"
                )
            await self.promise_repo.save_app(competitor_id, app.url)
        elif not check or not check.app_store_url:
            raise AppException("Add the app's App Store address first.", 409, code="NO_APP_STORE_LINK")

        await ensure_queue_available()
        if await self.promise_repo.start(competitor_id):
            try:
                await enqueue(check_promises_task, competitor_id)
            except AppException as exc:
                await self.promise_repo.fail(competitor_id, exc.message)
                raise


class PromiseChecker:
    """Checks one company's promises. Runs in the worker."""

    def __init__(
        self,
        firecrawl_client: FirecrawlClient | None = None,
        gemini_client: GeminiClient | None = None,
        app_store_client: AppStoreClient | None = None,
    ) -> None:
        self.firecrawl = firecrawl_client or FirecrawlClient()
        self.gemini = gemini_client or GeminiClient()
        self.app_store = app_store_client or AppStoreClient()

    async def check(self, competitor: Competitor, app_store_url: str) -> dict:
        """Returns the values to store. Raises ``AppException`` with a message for the user."""
        app = AppAddress.parse(app_store_url)
        if app is None:
            raise AppException("Add the app's App Store address first.")
        website = competitor.website.rstrip("/")
        try:
            await SnapshotService._validate_public_target(website)
        except ValueError as exc:
            raise AppException(f"{exc}.") from exc

        # The reviews are free, so a wrong app is noticed before anything is paid for.
        answer = await self.app_store.read(app)
        text = readable_text((await self.firecrawl.scrape(website))["markdown"])[:PAGE_TEXT_LIMIT]

        result = await self.gemini.generate_structured(
            prompt=self._prompt(competitor.company_name, text, answer.reviews),
            schema_class=FoundClaims,
            system_prompt=SYSTEM_PROMPT,
        )
        page = PageText(text)
        promises: dict[str, PromiseResult] = {}
        for found in result.claims:
            if page.contains(found.quote):
                promise = weigh(found, answer.reviews, website)
                promises.setdefault(promise.id, promise)
        logger.info(
            "Promises checked", competitor_id=competitor.id, found=len(result.claims), kept=len(promises)
        )
        dates = [review.date for review in answer.reviews if review.date]
        return {
            "checked_at": datetime.now(timezone.utc),
            "app_name": answer.name,
            "rating": answer.rating,
            "reviews_read": len(answer.reviews),
            "reviews_from": min(dates, default=None),
            "reviews_to": max(dates, default=None),
            "promises": [promise.model_dump(mode="json") for promise in promises.values()],
        }

    @staticmethod
    def _prompt(company_name: str, page_text: str, reviews: Sequence[Review]) -> str:
        numbered = "\n".join(
            f"[{number}] {review.stars}/5: {' '.join(review.text.split())[:REVIEW_LIMIT]}"
            for number, review in enumerate(reviews, 1)
        )
        return (
            f"Company: {company_name}\n\n"
            "1. Find up to 8 promises on the homepage that a customer could judge, such as speed, cost, safety "
            "or support. Leave out slogans, awards and customer numbers. quote must be copied word for word.\n"
            "2. For each promise list the reviews that speak about that exact point, with the words they use for "
            "it, copied word for word. Be strict: for '24/7 support' a review must be about when support can be "
            "reached, not about slow or poor support. For 'instant cashback' it must be about how fast cashback "
            "arrives, not about cashback in general. General praise or anger never counts. Most promises have "
            "few such reviews, and none is a good answer.\n\n"
            f"=== Homepage ===\n{page_text}\n\n=== Reviews ===\n{numbered}"
        )
