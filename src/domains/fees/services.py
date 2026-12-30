"""Fees domain — reading fees from a company's own pages.

The AI only finds the fees. A fee is kept when its quote is on the page and
the quote contains every figure; nothing is added up here or by the AI.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
from datetime import datetime, timezone

import structlog

from src.ai.clients.firecrawl import FirecrawlClient
from src.ai.clients.gemini import GeminiClient
from src.ai.exceptions import AIConfigurationException
from src.ai.text import PAGE_TEXT_LIMIT, readable_text
from src.domains.competitors.models import Competitor
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.competitors.watching import PageToWatch
from src.domains.evidence.quotes import PageText, figures_in
from src.domains.fees.repositories import FeeReadingRepository
from src.domains.fees.schemas import CompanyFees, Fee, FeePage, FeesResponse, FoundFee, FoundFees
from src.domains.snapshots.services import SnapshotService
from src.exceptions import AIExecutionException, AppException

logger = structlog.get_logger(__name__)

FEE_PAGE_KINDS = ("fees", "terms", "pricing")
#: Characters of all pages together; a free Gemini key allows a limited amount per minute.
TOTAL_TEXT_LIMIT = 300_000
PARALLEL_READS = 2

SYSTEM_PROMPT = (
    "You extract fees and charges from a company's own pages. Copy, never calculate, and never use outside "
    "knowledge. List only what the company charges its customers."
)

_UP_TO = re.compile(r"\b(up\s?to|max|maximum|not exceed\w*|below|less than|within)\b", re.IGNORECASE)
_FROM = re.compile(r"\b(from|start\w*|onwards?|min|minimum|at least|above|more than)\b", re.IGNORECASE)


def _close_range(low: float | None, high: float | None, quote: str) -> tuple[float | None, float | None]:
    """Leaves one end open only when the page says "up to" or "from"."""
    if low is None and not _UP_TO.search(quote):
        return high, high
    if high is None and not _FROM.search(quote):
        return low, low
    return low, high


def fee_pages(competitor: Competitor) -> list[PageToWatch]:
    """Returns the watched pages that can list fees."""
    return [page for page in competitor.pages_to_watch if page["kind"] in FEE_PAGE_KINDS]


def prove(found: FoundFee, texts: list[tuple[str, PageText]]) -> Fee | None:
    """Returns the fee with its source, or None when the pages do not prove it."""
    # The page the AI names comes first; the others in case it miscounted.
    order = sorted(range(len(texts)), key=lambda index: index != found.page - 1)
    source = next(
        (
            texts[i][0]
            for i in order
            if texts[i][1].contains(found.quote) and texts[i][1].names_near(found.quote, found.name)
        ),
        None,
    )
    if source is None:
        return None

    stated = [n for n in (found.low, found.high, found.minimum, found.maximum) if n is not None]
    if not stated or (found.low is None and found.high is None):
        return None
    if not {round(number, 4) for number in stated} <= figures_in(found.quote):
        return None
    if found.low is not None and found.high is not None and found.low > found.high:
        return None

    details = found.model_dump(exclude={"page"})
    details["low"], details["high"] = _close_range(found.low, found.high, found.quote)
    currency = (found.currency or "").strip().upper()
    has_money = found.charge == "fixed" or found.minimum is not None or found.maximum is not None
    details["currency"] = currency if has_money and len(currency) == 3 and currency.isalpha() else None
    if found.charge == "fixed":
        details["minimum"] = details["maximum"] = None
    key = "|".join(str(details[name]) for name in ("product", "name", "charge", "when", "low", "high", "condition"))
    return Fee(id=hashlib.sha256(key.casefold().encode()).hexdigest()[:12], source_url=source, **details)


class FeeService:
    """Lists fees and starts new readings."""

    def __init__(
        self, fee_repository: FeeReadingRepository, competitor_repository: CompetitorRepository
    ) -> None:
        self.fee_repo = fee_repository
        self.competitor_repo = competitor_repository

    async def get_fees(self, user_id: str) -> FeesResponse:
        """Returns one entry for each company the user follows."""
        readings = await self.fee_repo.get_by_user(user_id)
        items = []
        for competitor in await self.competitor_repo.get_by_user(user_id):
            item = CompanyFees(
                competitor_id=competitor.id,
                company_name=competitor.company_name,
                is_own_company=competitor.is_own_company,
            )
            if reading := readings.get(competitor.id):
                status, error = reading.visible_state()
                item = CompanyFees.model_validate(
                    {
                        **item.model_dump(),
                        "read_at": reading.read_at,
                        "status": status,
                        "error": error,
                        "pages": reading.pages or [],
                        "fees": reading.fees or [],
                        "left_out": reading.left_out,
                    }
                )
            items.append(item)
        items.sort(key=lambda c: (not c.is_own_company, c.company_name.casefold()))
        return FeesResponse(items=items, total=len(items))

    async def start_reading(self, user_id: str, competitor_id: str) -> None:
        """Queues a reading unless one is under way."""
        competitor = await self.competitor_repo.get_by_id(competitor_id)
        if not competitor or competitor.user_id != user_id:
            raise ValueError("Competitor not found")
        if not fee_pages(competitor):
            raise AppException(
                "Add the address of a fees, terms or pricing page first.", 409, code="NO_FEE_PAGES"
            )

        from src.jobs.queue import enqueue, ensure_queue_available  # noqa: PLC0415
        from src.jobs.tasks import read_fees_task  # noqa: PLC0415

        await ensure_queue_available()
        if await self.fee_repo.start(competitor_id):
            try:
                await enqueue(read_fees_task, competitor_id)
            except AppException as exc:
                await self.fee_repo.fail(competitor_id, exc.message)
                raise


class FeeReader:
    """Reads one company's fees. Runs in the worker."""

    def __init__(
        self,
        firecrawl_client: FirecrawlClient | None = None,
        gemini_client: GeminiClient | None = None,
    ) -> None:
        self.firecrawl = firecrawl_client or FirecrawlClient()
        self.gemini = gemini_client or GeminiClient()

    async def read(self, competitor: Competitor) -> dict:
        """Returns the values to store. Raises ``AppException`` with a message for the user."""
        chosen = fee_pages(competitor)
        slots = asyncio.Semaphore(PARALLEL_READS)

        async def fetch(url: str) -> str | None:
            async with slots:
                try:
                    await SnapshotService._validate_public_target(url)
                    return readable_text((await self.firecrawl.scrape(url))["markdown"])
                except AIConfigurationException:
                    raise
                except (AIExecutionException, ValueError) as exc:
                    logger.warning("Fee page could not be read", page_url=url, error=str(exc))
                    return None

        texts = await asyncio.gather(*(fetch(page["url"]) for page in chosen))
        limit = min(PAGE_TEXT_LIMIT, TOTAL_TEXT_LIMIT // max(1, sum(bool(text) for text in texts)))
        pages = [
            FeePage(
                url=page["url"], label=page["label"], read=bool(text), shortened=len(text or "") > limit
            )
            for page, text in zip(chosen, texts, strict=True)
        ]
        read = [(page["url"], text[:limit]) for page, text in zip(chosen, texts, strict=True) if text]
        if not read:
            raise AppException(
                "None of the fee pages could be opened. Check their addresses, or add the page that lists the fees."
            )

        result = await self.gemini.generate_structured(
            prompt=self._prompt(competitor.company_name, read),
            schema_class=FoundFees,
            system_prompt=SYSTEM_PROMPT,
        )
        sources = [(url, PageText(text)) for url, text in read]
        proven: dict[str, Fee] = {}
        left_out = 0
        for found in result.fees:
            fee = prove(found, sources)
            if fee is None:
                left_out += 1
            else:
                proven.setdefault(fee.id, fee)
        logger.info("Fees read", competitor_id=competitor.id, kept=len(proven), left_out=left_out)
        return {
            "read_at": datetime.now(timezone.utc),
            "pages": [page.model_dump() for page in pages],
            "fees": [fee.model_dump() for fee in proven.values()],
            "left_out": left_out,
        }

    @staticmethod
    def _prompt(company_name: str, pages: list[tuple[str, str]]) -> str:
        parts = [f"=== Page {number}: {url} ===\n{text}" for number, (url, text) in enumerate(pages, 1)]
        return (
            f"Company: {company_name}\n\n"
            "List every fee, charge and interest rate a customer of this company can pay.\n"
            "- Make one entry for each combination of product, fee and condition.\n"
            "- quote must be copied word for word from one place on the page and contain every figure of the entry. "
            "In a table, copy the whole row with its name.\n"
            "- Write figures as numbers: 2% is 2, ₹1.5 lakh is 150000, 50 paise is 0.5, and ₹5 per ₹1,000 is 0.5 percent.\n"
            "- Keep fees of zero, such as 'Zero joining fee', with low and high 0.\n"
            "- A table of steps for one fee is one entry: low and high are its lowest and highest fee, and the "
            "quote runs from the first step to the last.\n"
            "- Put steps, limits and rules in condition.\n"
            "- condition says when the fee applies at all. Put charges by others, such as the customer's own bank "
            "or mobile operator, in note.\n"
            "- '₹500 or 30%, whichever is lower' is a percent fee with low and high 30 and maximum 500; "
            "'whichever is higher' gives minimum 500 instead.\n"
            "- Leave low empty only for 'up to', and high only for 'from'.\n"
            "- A sentence that adds tax such as GST to fees in general sets tax_extra for every fee it covers.\n"
            "- Leave out examples, credit limits, loan amounts, cashback, and fees of other companies.\n"
            "- If the pages list no fees, return an empty list.\n\n" + "\n\n".join(parts)
        )
