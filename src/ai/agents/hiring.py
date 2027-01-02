"""HiringAgent — job posting trend analysis using Tavily and Gemini."""

from __future__ import annotations

import json

import structlog

from src.ai.agents.base import BaseAgent
from src.ai.agents.search_results import usable_results
from src.ai.clients.firecrawl import FirecrawlClient
from src.ai.clients.gemini import GeminiClient
from src.ai.clients.tavily import TavilyClient
from src.ai.exceptions import AIConfigurationException, FirecrawlException
from src.ai.schemas import HiringAgentInput, HiringAgentOutput
from src.ai.text import careers_link, is_same_site, readable_text

logger = structlog.get_logger(__name__)

#: Characters of the company's own jobs page sent to the AI.
CAREERS_TEXT_LIMIT = 30_000

#: Services companies use to publish their own openings.
CAREER_PAGE_HOSTS = (
    "https://ashbyhq.com",
    "https://greenhouse.io",
    "https://lever.co",
    "https://myworkdayjobs.com",
    "https://smartrecruiters.com",
    "https://workable.com",
)


class HiringAgent(BaseAgent[HiringAgentInput, HiringAgentOutput]):
    """Analyses competitor hiring activity and open roles via Tavily and Gemini."""

    agent_name = "HiringAgent"

    def __init__(
        self,
        tavily_client: TavilyClient | None = None,
        gemini_client: GeminiClient | None = None,
        firecrawl_client: FirecrawlClient | None = None,
    ) -> None:
        self.tavily = tavily_client or TavilyClient()
        self.gemini = gemini_client or GeminiClient()
        self.firecrawl = firecrawl_client or FirecrawlClient()

    async def _own_jobs_page(self, homepage: str) -> tuple[str, str] | None:
        """Reads the jobs page the homepage links to. Returns its address and text, or None."""
        try:
            address = careers_link((await self.firecrawl.scrape(homepage))["markdown"], homepage)
            if address is None:
                return None
            return address, readable_text((await self.firecrawl.scrape(address))["markdown"])
        except (AIConfigurationException, FirecrawlException) as exc:
            # The search may still find openings.
            logger.warning("The jobs page could not be read", error=str(exc))
            return None

    async def _execute(self, input: HiringAgentInput) -> HiringAgentOutput:  # noqa: A002
        """Query Tavily for careers/jobs and analyze growth signals using Gemini."""
        search_query = f"{input.competitor_name} careers open positions job listings hiring"
        found = await self.tavily.search(
            query=search_query,
            max_results=5,
        )
        search_results = usable_results(found)
        own_page = await self._own_jobs_page(input.competitor_url)
        own_page_text = (
            f"The company's own jobs page, {own_page[0]}:\n{own_page[1][:CAREERS_TEXT_LIMIT]}\n\n"
            f"Take the openings from this page first. "
            if own_page
            else ""
        )

        formatted_results = json.dumps(search_results, indent=2)

        prompt = (
            f"Competitor Name: {input.competitor_name}\n"
            f"Competitor Website: {input.competitor_url}\n"
            f"Max Postings Requested: {input.max_postings}\n\n"
            f"Raw Search Results from Tavily (Careers & Jobs):\n{formatted_results}\n\n"
            f"{own_page_text}"
            f"Leave out jobs at another company with a similar name, and results that only contain the word. "
            f"List in source_urls only the addresses you used. "
            f"Extract active job postings for {input.competitor_name}, with the department and location of each. "
            f"Give skills and locations only when the listing states them. Judge the overall hiring growth signal (hiring, stable, contracting). "
            f"Give a total only if {input.competitor_name}'s own careers page states it. "
            f"Job boards count old, repeated and unrelated jobs, so never use their totals."
        )

        system_prompt = (
            "You are a tech industry recruitment and organizational strategy analyst. "
            "Extract job openings and organizational hiring signals from search data."
        )

        result = await self.gemini.extract_structured(
            prompt=prompt,
            schema_class=HiringAgentOutput,
            system_prompt=system_prompt,
        )
        addresses = {r["url"] for r in search_results if r.get("url")}
        own_pages = (input.competitor_url, *CAREER_PAGE_HOSTS)
        if own_page:
            addresses.add(own_page[0])
            own_pages += (own_page[0],)
        result.source_urls = [url for url in dict.fromkeys(result.source_urls) if url in addresses]
        if not any(is_same_site(url, page) for url in result.source_urls for page in own_pages):
            result.total_open_roles = None
        return result
