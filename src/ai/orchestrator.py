"""IntelligenceOrchestrator — coordinates the full competitor analysis pipeline.

Architecture
------------
The orchestrator is the single entry point for the AI pipeline. It:

1. Loads the Report and its associated Competitor from the database.
2. Builds typed inputs for each parallel agent.
3. Runs Research, News, Pricing, and Hiring agents concurrently via
   ``asyncio.gather()`` — no sequential bottlenecks.
4. Passes the aggregated signal to the ReportGenerationAgent.
5. Writes all result fields back to the Report row via the repository.

Clean Architecture boundary
----------------------------
The orchestrator is constructed with a ``ReportRepository`` that is
*injected* from the Celery task. This means:
- It never creates its own DB sessions.
- It has no knowledge of Celery, FastAPI, or HTTP.
- It is unit-testable with a mock repository (no DB needed).
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

import structlog
from pydantic import BaseModel

from src.ai.agents.base import BaseAgent
from src.ai.agents.hiring import HiringAgent
from src.ai.agents.news import NewsAgent
from src.ai.agents.pricing import PricingAgent
from src.ai.agents.report_generation import ReportGenerationAgent
from src.ai.agents.research import ResearchAgent
from src.ai.clients.shared_pages import SharedPages
from src.ai.schemas import (
    AgentInput,
    HiringAgentInput,
    HiringAgentOutput,
    NewsAgentInput,
    NewsAgentOutput,
    OrchestratorResult,
    PricingAgentInput,
    PricingAgentOutput,
    ReportGenerationAgentInput,
    ReportGenerationAgentOutput,
    ResearchAgentInput,
    ResearchAgentOutput,
)
from src.domains.competitors.models import Competitor
from src.domains.competitors.watching import pricing_url
from src.domains.reports.models import Report
from src.domains.reports.repositories import ReportRepository
from src.exceptions import AIExecutionException

logger = structlog.get_logger(__name__)

#: What each parallel agent contributes, in the order the agents are run.
SIGNAL_LABELS = ("website overview", "recent news", "pricing", "hiring")

#: The same steps as they are named in the stored findings, with their types.
FINDINGS = {
    "research": ResearchAgentOutput,
    "news": NewsAgentOutput,
    "pricing": PricingAgentOutput,
    "hiring": HiringAgentOutput,
}
#: The texts of a report, named alike in the AI's answer and in the database.
REPORT_TEXTS = (
    "summary", "strengths", "weaknesses", "opportunities", "threats",
    "pricing_analysis", "feature_analysis", "market_position",
)
#: Findings of a report that failed at its last step are used again for this long.
FINDINGS_LIFETIME = timedelta(hours=24)


class IntelligenceOrchestrator:
    """Coordinates all AI agents and writes results to the database.

    Parameters
    ----------
    report_id:
        UUID of the ``Report`` row that has already been created and set
        to ``status='processing'`` by the Celery task before calling this.
    repository:
        A ``ReportRepository`` bound to an open ``AsyncSession``. The
        session lifecycle is managed by the Celery task, not here.
    """

    def __init__(self, report_id: str, repository: ReportRepository) -> None:
        self.report_id = report_id
        self.repository = repository
        self._log = logger.bind(report_id=report_id)

        # Three agents read the homepage, which is fetched and paid for once.
        pages = SharedPages()
        self._research_agent = ResearchAgent(firecrawl_client=pages)
        self._news_agent = NewsAgent()
        self._pricing_agent = PricingAgent(firecrawl_client=pages)
        self._hiring_agent = HiringAgent(firecrawl_client=pages)
        self._report_agent = ReportGenerationAgent()

    async def run_pipeline(self) -> OrchestratorResult:
        """Execute the full analysis pipeline and persist results.

        Steps
        -----
        1. Load the Report (and its Competitor via selectin relationship).
        2. Build per-agent inputs from the Competitor data.
        3. Run parallel agents concurrently.
        4. Synthesise with the ReportGenerationAgent.
        5. Write all output fields back to the Report row.

        Returns
        -------
        OrchestratorResult
            The full typed result — also written to DB by this method.

        Raises
        ------
        ValueError
            If the report_id does not exist in the database.
        AIExecutionException
            If no source could be used. When only some fail, the report is
            written from the rest and says what is missing.
        RuntimeError
            If the associated competitor record is missing (data integrity issue).
        """
        self._log.info("intelligence_orchestrator_started")

        report = await self.repository.get_by_id(self.report_id)
        if report is None:
            raise ValueError(f"Report not found: {self.report_id}")
        competitor = report.competitor
        if competitor is None:
            raise RuntimeError(
                f"Report {self.report_id} has no associated competitor — data integrity issue"
            )
        self._log.info(
            "Loaded report and competitor",
            competitor_id=competitor.id,
            competitor_name=competitor.company_name,
        )

        page = pricing_url(competitor.pages_to_watch, str(competitor.website))
        findings, missing = await self._collect(competitor, page)
        output = await self._write_report(report, findings, page)

        # Stated by the application, not left to the model, so it is always there.
        if missing:
            output.summary = (
                f"{output.summary.rstrip()}\n\n"
                f"Not included in this report: {', '.join(missing)}. "
                "This information could not be collected."
            )
        if findings.pricing is None:
            output.pricing_analysis = "Pricing information could not be collected for this report."

        await self._store(report, findings, output)
        self._log.info("Orchestrator pipeline completed successfully")
        return OrchestratorResult(
            report_generation=output, **{name: getattr(findings, name) for name in FINDINGS}
        )

    async def _collect(
        self, competitor: Competitor, pricing_page: str
    ) -> tuple[ReportGenerationAgentInput, list[str]]:
        """Runs the four agents side by side. Returns their findings and the names of what is missing."""
        company = {
            "competitor_id": competitor.id,
            "competitor_name": competitor.company_name,
            "competitor_url": str(competitor.website),
        }
        pricing_input = PricingAgentInput(**company, pricing_url=pricing_page)
        saved = await self._saved_findings(pricing_input)

        async def findings(name: str, agent: BaseAgent, agent_input: AgentInput) -> BaseModel:
            return saved.get(name) or await agent.run(agent_input)

        self._log.info("Running parallel agents")
        # In the order of FINDINGS and SIGNAL_LABELS.
        outcomes = await asyncio.gather(
            findings("research", self._research_agent, ResearchAgentInput(**company)),
            findings("news", self._news_agent, NewsAgentInput(**company, days_back=30)),
            findings("pricing", self._pricing_agent, pricing_input),
            findings("hiring", self._hiring_agent, HiringAgentInput(**company, max_postings=20)),
            return_exceptions=True,
        )
        failures = [outcome for outcome in outcomes if isinstance(outcome, BaseException)]
        for failure in failures:
            # Only a source that could not be used may be left out of the report.
            if not isinstance(failure, AIExecutionException):
                raise failure
        if len(failures) == len(outcomes):
            raise failures[0]

        missing = [
            label
            for label, outcome in zip(SIGNAL_LABELS, outcomes, strict=True)
            if isinstance(outcome, BaseException)
        ]
        if missing:
            self._log.warning("Continuing without some signals", missing=missing)
        self._log.info("Parallel agents completed")
        found = {
            name: None if isinstance(outcome, BaseException) else outcome
            for name, outcome in zip(FINDINGS, outcomes, strict=True)
        }
        return ReportGenerationAgentInput(**company, **found), missing

    async def _write_report(
        self, report: Report, findings: ReportGenerationAgentInput, pricing_page: str
    ) -> ReportGenerationAgentOutput:
        """Has the AI write the report. If that fails, the findings are kept for the next attempt."""
        try:
            output = await self._report_agent.run(findings)
        except AIExecutionException:
            # The next attempt then needs one request instead of five.
            report.raw_ai_response = json.dumps(
                {**findings.model_dump(mode="json"), "pricing_url": pricing_page}, ensure_ascii=False
            )
            await self.repository.update(report)
            raise
        self._log.info("Report generation agent completed")
        return output

    async def _store(
        self, report: Report, findings: ReportGenerationAgentInput, output: ReportGenerationAgentOutput
    ) -> None:
        """Writes the texts to the Report row, next to the findings they are based on."""
        for name in REPORT_TEXTS:
            setattr(report, name, getattr(output, name))
        # Store the actual agent results. Never ask the model to reconstruct its inputs.
        report.raw_ai_response = json.dumps({
            **findings.model_dump(mode="json"),
            "swot": output.swot.model_dump(),
            "recommendations": [rec.model_dump() for rec in output.recommendations],
        }, ensure_ascii=False)
        await self.repository.update(report)
        self._log.info("Report fields persisted to database")

    async def _saved_findings(self, wanted: PricingAgentInput) -> dict[str, BaseModel]:
        """Returns the finished steps of a recent report that failed at its last step."""
        raw = await self.repository.get_unfinished_findings(
            wanted.competitor_id, datetime.now(timezone.utc) - FINDINGS_LIFETIME
        )
        try:
            stored = json.loads(raw) if isinstance(raw, str) else {}
            if (stored.get("competitor_url"), stored.get("pricing_url")) != (
                wanted.competitor_url,
                wanted.pricing_url,
            ):
                return {}
            found = {name: kind.model_validate(stored[name]) for name, kind in FINDINGS.items() if stored.get(name)}
        except (ValueError, AttributeError):
            return {}
        if found:
            self._log.info("Using findings of an unfinished report", steps=list(found))
        return found
