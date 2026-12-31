"""NewsAgent — press release and news mention collection using Tavily and Gemini."""

from __future__ import annotations

import json
from src.ai.agents.base import BaseAgent
from src.ai.agents.search_results import usable_results
from src.ai.clients.gemini import GeminiClient
from src.ai.clients.tavily import TavilyClient
from src.ai.schemas import NewsAgentInput, NewsAgentOutput, NewsItem


def _used_sources(result: NewsAgentOutput, search_results: list[dict[str, str]]) -> list[str]:
    """Keeps one item for each event and lists the articles used. Drops addresses the search did not return."""
    events: dict[str, NewsItem] = {}
    for number, item in enumerate(result.items):
        events.setdefault((item.event or f"#{number}").strip().casefold(), item)
    result.items = list(events.values())
    found = {row["url"] for row in search_results if row.get("url")}
    for item in result.items:
        if item.url not in found:
            item.url = None
        item.other_urls = [url for url in dict.fromkeys(item.other_urls) if url in found and url != item.url]
    return list(dict.fromkeys(url for item in result.items for url in (item.url, *item.other_urls) if url))


class NewsAgent(BaseAgent[NewsAgentInput, NewsAgentOutput]):
    """Collects and analyses recent news coverage about the competitor via Tavily and Gemini.

    Identifies key themes, overall media sentiment, and recent strategic announcements.
    """

    agent_name = "NewsAgent"

    def __init__(
        self,
        tavily_client: TavilyClient | None = None,
        gemini_client: GeminiClient | None = None,
    ) -> None:
        self.tavily = tavily_client or TavilyClient()
        self.gemini = gemini_client or GeminiClient()

    async def _execute(self, input: NewsAgentInput) -> NewsAgentOutput:  # noqa: A002
        """Query Tavily for news and analyze sentiment / themes using Gemini."""
        search_query = f"{input.competitor_name} company news"
        found = await self.tavily.search(
            query=search_query,
            days=input.days_back,
            topic="news",
            max_results=10,
        )
        search_results = usable_results(found)

        formatted_results = json.dumps(search_results, indent=2)

        prompt = (
            f"Competitor Name: {input.competitor_name}\n"
            f"Competitor Website: {input.competitor_url}\n"
            f"Recency Window: {input.days_back} days\n\n"
            f"Raw Search Results from Tavily:\n{formatted_results}\n\n"
            f"Analyze the search results for {input.competitor_name}. Leave out results about another company or "
            f"thing with a similar name, and results that only mention it in passing. Return one item for each event: when several articles report the same event, "
            f"use the most detailed one, give the others' important facts in its summary and list their addresses in other_urls. "
            f"When articles differ, give the more careful version: an approval that one of them calls in-principle is in-principle. "
            f"Keep separate plans separate, and keep limits such as 'up to'. Extract individual news items with "
            f"headlines, sources, the published_date given (null when there is none), the url copied exactly, sentiment, and short summaries. "
            f"Compare the date with the text. When the text is about an earlier time, such as figures of years "
            f"ago, leave the result out. Leave out outage trackers and status pages built from user reports. "
            f"When a source gives a rank, add the size or share behind it, and mention losses and growth it states. "
            f"Owners selling their shares is not a sign of confidence. Name whoever holds a view or a doubt, as the "
            f"article does. Leave out share price pages, and results of a quarter that an article reported earlier. "
            f"Report bad news and open conditions as carefully as good news: a deal that still needs approval is "
            f"planned, not secured, and a mixed story is not positive. "
            f"Classify overall media sentiment and extract recurring themes."
        )

        system_prompt = (
            "You are a professional financial and media news analyst. "
            "Examine search results and extract accurate, structured news intelligence."
        )

        result = await self.gemini.extract_structured(
            prompt=prompt,
            schema_class=NewsAgentOutput,
            system_prompt=system_prompt,
        )
        result.source_urls = _used_sources(result, search_results)
        return result
