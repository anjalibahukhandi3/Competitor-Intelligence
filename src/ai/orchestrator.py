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
    ResearchAgentInput,
    ResearchAgentOutput,
)
from src.domains.competitors.watching import pricing_url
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

        # Two agents read the homepage, which is fetched and paid for once.
        pages = SharedPages()
        self._research_agent = ResearchAgent(firecrawl_client=pages)
        self._news_agent = NewsAgent()
        self._pricing_agent = PricingAgent(firecrawl_client=pages)
        self._hiring_agent = HiringAgent()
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

        # ----------------------------------------------------------------
        # Step 1: Load report + competitor
        # ----------------------------------------------------------------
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

        # ----------------------------------------------------------------
        # Step 2: Build agent inputs
        # ----------------------------------------------------------------
        base_kwargs = dict(
            competitor_id=competitor.id,
            competitor_name=competitor.company_name,
            competitor_url=str(competitor.website),
        )

        research_input = ResearchAgentInput(**base_kwargs)
        news_input = NewsAgentInput(**base_kwargs, days_back=30)
        pricing_input = PricingAgentInput(
            **base_kwargs, pricing_url=pricing_url(competitor.pages_to_watch, str(competitor.website))
        )
        hiring_input = HiringAgentInput(**base_kwargs, max_postings=20)

        # ----------------------------------------------------------------
        # Step 3: Run parallel agents
        # ----------------------------------------------------------------
        self._log.info("Running parallel agents")

        saved = await self._saved_findings(pricing_input)

        async def findings(name: str, agent: BaseAgent, agent_input: AgentInput) -> BaseModel:
            return saved.get(name) or await agent.run(agent_input)

        outcomes = await asyncio.gather(
            findings("research", self._research_agent, research_input),
            findings("news", self._news_agent, news_input),
            findings("pricing", self._pricing_agent, pricing_input),
            findings("hiring", self._hiring_agent, hiring_input),
            return_exceptions=True,
        )
        failures = [outcome for outcome in outcomes if isinstance(outcome, BaseException)]
        for failure in failures:
            # Only a source that could not be used may be left out of the report.
            if not isinstance(failure, AIExecutionException):
                raise failure
        if len(failures) == len(outcomes):
            raise failures[0]

        research_result, news_result, pricing_result, hiring_result = (
            None if isinstance(outcome, BaseException) else outcome for outcome in outcomes
        )
        missing = [
            label
            for label, outcome in zip(SIGNAL_LABELS, outcomes, strict=True)
            if isinstance(outcome, BaseException)
        ]
        if missing:
            self._log.warning("Continuing without some signals", missing=missing)

        self._log.info("Parallel agents completed")

        # ----------------------------------------------------------------
        # Step 4: Synthesise with ReportGenerationAgent
        # ----------------------------------------------------------------
        report_input = ReportGenerationAgentInput(
            competitor_id=competitor.id,
            competitor_name=competitor.company_name,
            competitor_url=str(competitor.website),
            research=research_result,
            news=news_result,
            pricing=pricing_result,
            hiring=hiring_result,
        )

        try:
            report_output = await self._report_agent.run(report_input)
        except AIExecutionException:
            # The next attempt then needs one request instead of five.
            report.raw_ai_response = json.dumps(
                {**report_input.model_dump(mode="json"), "pricing_url": pricing_input.pricing_url},
                ensure_ascii=False,
            )
            await self.repository.update(report)
            raise
        self._log.info("Report generation agent completed")

        # Stated by the application, not left to the model, so it is always there.
        if missing:
            report_output.summary = (
                f"{report_output.summary.rstrip()}\n\n"
                f"Not included in this report: {', '.join(missing)}. "
                "This information could not be collected."
            )
        if pricing_result is None:
            report_output.pricing_analysis = (
                "Pricing information could not be collected for this report."
            )

        # ----------------------------------------------------------------
        # Step 5: Persist all result fields to the Report row
        # ----------------------------------------------------------------
        report.summary = report_output.summary
        report.strengths = report_output.strengths
        report.weaknesses = report_output.weaknesses
        report.opportunities = report_output.opportunities
        report.threats = report_output.threats
        report.pricing_analysis = report_output.pricing_analysis
        report.feature_analysis = report_output.feature_analysis
        report.market_position = report_output.market_position
        # Store the actual agent results. Never ask the model to reconstruct its inputs.
        report.raw_ai_response = json.dumps({
            **report_input.model_dump(mode="json"),
            "swot": report_output.swot.model_dump(),
            "recommendations": [rec.model_dump() for rec in report_output.recommendations],
        }, ensure_ascii=False)

        await self.repository.update(report)
        self._log.info("Report fields persisted to database")

        result = OrchestratorResult(
            report_generation=report_output,
            research=research_result,
            news=news_result,
            pricing=pricing_result,
            hiring=hiring_result,
        )

        self._log.info("Orchestrator pipeline completed successfully")
        return result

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
