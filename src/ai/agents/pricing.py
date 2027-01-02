"""PricingAgent — pricing page extraction and tier analysis using Firecrawl and Gemini."""

from __future__ import annotations

from src.ai.agents.base import BaseAgent
from src.ai.clients.firecrawl import FirecrawlClient
from src.ai.clients.gemini import GeminiClient
from src.ai.exceptions import FirecrawlException
from src.ai.schemas import PricingAgentInput, PricingAgentOutput
from src.ai.text import PAGE_TEXT_LIMIT, readable_text, same_page
from src.ai.quotes import PageText, figures_in


class PricingAgent(BaseAgent[PricingAgentInput, PricingAgentOutput]):
    """Extracts and structures the competitor's pricing model via Firecrawl and Gemini.

    Identifies all tiers, prices, billing cycles, and key feature differentiators.
    """

    agent_name = "PricingAgent"

    def __init__(
        self,
        firecrawl_client: FirecrawlClient | None = None,
        gemini_client: GeminiClient | None = None,
    ) -> None:
        self.firecrawl = firecrawl_client or FirecrawlClient()
        self.gemini = gemini_client or GeminiClient()

    async def _execute(self, input: PricingAgentInput) -> PricingAgentOutput:  # noqa: A002
        """Crawl competitor pricing page and normalize tiers using Gemini."""
        pricing_url = input.pricing_url or f"{input.competitor_url.rstrip('/')}/pricing"

        try:
            scrape_result = await self.firecrawl.scrape(pricing_url)
        except FirecrawlException:
            # Fallback to main URL if /pricing URL fails or doesn't exist
            pricing_url = input.competitor_url
            scrape_result = await self.firecrawl.scrape(pricing_url)
        else:
            if await self._shows_homepage(scrape_result, pricing_url, input.competitor_url):
                pricing_url = input.competitor_url

        return await self.extract(
            input.competitor_name, pricing_url, scrape_result.get("markdown", "")
        )

    async def _shows_homepage(
        self, page: dict[str, str], pricing_url: str, homepage_url: str
    ) -> bool:
        """Tells whether the site answered the pricing address with its homepage.

        Some sites do that for every unknown address, with a normal status.
        """
        if pricing_url.rstrip("/") == homepage_url.rstrip("/"):
            return False
        try:
            homepage = await self.firecrawl.scrape(homepage_url)
        except FirecrawlException:
            return False
        return same_page(page.get("markdown", ""), homepage.get("markdown", ""))

    async def extract(
        self, competitor_name: str, pricing_url: str, markdown_content: str
    ) -> PricingAgentOutput:
        """Reads the plans and prices from the text of a pricing page."""
        prompt = (
            f"Competitor Name: {competitor_name}\n"
            f"Page read: {pricing_url}\n\n"
            f"Scraped Pricing Page Content:\n"
            f"{readable_text(markdown_content)[:PAGE_TEXT_LIMIT]}\n\n"
            f"Extract all pricing tiers, prices, billing cycles, key features, and determine "
            f"whether a free tier or enterprise tier exists, along with overall pricing model. "
            f"Copy each price exactly as shown, with its currency and period. "
            f"List only what {competitor_name} charges its customers for its own products. "
            f"If the page shows no plans, return no tiers. "
            f"Put every other main charge in other_charges, above all interest, transfer, late and penalty "
            f"fees, even when the page advertises something as free. "
            f"Name the product each charge belongs to, from the section it stands in: a transfer fee listed "
            f"with a credit card says nothing about transfers from an account. When a price has a footnote "
            f"mark, put what the footnote says in condition, or that the page adds conditions. When tax such as "
            f"GST is added to a charge, say so in condition. "
            f"List surcharges on kinds of payment, such as fuel, rent or wallet loading, one by one. "
            f"What a product pays or waives, such as savings and deposit interest with their range, or a zero "
            f"joining fee, belongs in the key features of its tier. An account or card without a plan price is "
            f"a tier too, with the price the page states."
        )

        system_prompt = (
            "You are a SaaS pricing strategy analyst. "
            "Extract and normalize pricing models, plans, and tier feature lists into structured JSON."
        )

        result = await self.gemini.extract_structured(
            prompt=prompt,
            schema_class=PricingAgentOutput,
            system_prompt=system_prompt,
        )
        result.source_urls = [pricing_url]
        page = PageText(markdown_content)
        result.other_charges = [
            charge
            for charge in result.other_charges
            if page.contains(charge.quote) and figures_in(charge.amount) <= figures_in(charge.quote)
        ]
        return result
