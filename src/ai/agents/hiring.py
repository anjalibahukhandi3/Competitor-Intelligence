"""HiringAgent — job posting trend analysis using Tavily and Gemini."""

from __future__ import annotations

import json
from src.ai.agents.base import BaseAgent
from src.ai.agents.search_results import usable_results
from src.ai.clients.gemini import GeminiClient
from src.ai.clients.tavily import TavilyClient
from src.ai.schemas import HiringAgentInput, HiringAgentOutput
from src.ai.text import is_same_site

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
    ) -> None:
        self.tavily = tavily_client or TavilyClient()
        self.gemini = gemini_client or GeminiClient()

    async def _execute(self, input: HiringAgentInput) -> HiringAgentOutput:  # noqa: A002
        """Query Tavily for careers/jobs and analyze growth signals using Gemini."""
        search_query = f"{input.competitor_name} careers open positions job listings hiring"
        found = await self.tavily.search(
            query=search_query,
            max_results=5,
        )
        search_results = usable_results(found)

        formatted_results = json.dumps(search_results, indent=2)

        prompt = (
            f"Competitor Name: {input.competitor_name}\n"
            f"Competitor Website: {input.competitor_url}\n"
            f"Max Postings Requested: {input.max_postings}\n\n"
            f"Raw Search Results from Tavily (Careers & Jobs):\n{formatted_results}\n\n"
            f"Leave out jobs at another company with a similar name, and results that only contain the word. "
            f"List in source_urls only the results you used. "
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
        result.source_urls = [url for url in dict.fromkeys(result.source_urls) if url in addresses]
        own_pages = (input.competitor_url, *CAREER_PAGE_HOSTS)
        if not any(is_same_site(url, page) for url in result.source_urls for page in own_pages):
            result.total_open_roles = None
        return result
