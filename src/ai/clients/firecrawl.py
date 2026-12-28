"""Async Firecrawl API client for web scraping and content extraction."""

from __future__ import annotations

import asyncio
import time
import httpx
import structlog

from src.ai.exceptions import AIConfigurationException, FirecrawlException
from src.config import settings
from src.core.provider_policy import RETRYABLE_STATUS_CODES, is_api_key_configured

logger = structlog.get_logger(__name__)


class FirecrawlClient:
    """Async HTTP client for Firecrawl REST API (api.firecrawl.dev)."""

    BASE_URL = "https://api.firecrawl.dev/v1"

    def __init__(self, api_key: str | None = None, timeout: float = 30.0) -> None:
        self.api_key = api_key or settings.external.firecrawl_api_key
        self.timeout = timeout

    async def scrape(self, url: str, retries: int = 3) -> dict[str, str | int | None]:
        """Scrapes a URL and returns its markdown content and page metadata.

        Parameters
        ----------
        url : str
            The website URL to scrape.
        retries : int
            Number of retries for transient errors (5xx / 429).

        Returns
        -------
        dict[str, str | int | None]
            Dictionary containing 'markdown', 'title', 'description', and
            'status_code' (the HTTP status of the scraped page, when known).
        """
        log = logger.bind(target_url=url, client="FirecrawlClient")

        if not is_api_key_configured(self.api_key):
            log.warning("Firecrawl API key is missing or default placeholder")
            raise AIConfigurationException("Firecrawl API key is not configured.")

        endpoint = f"{self.BASE_URL}/scrape"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "url": url,
            "formats": ["markdown"],
        }

        start_time = time.perf_counter()
        attempt = 0

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            while attempt < retries:
                attempt += 1
                try:
                    log.info("Requesting Firecrawl scrape", attempt=attempt)
                    response = await client.post(endpoint, json=payload, headers=headers)
                    duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

                    if response.status_code == 200:
                        data = response.json().get("data", {})
                        markdown = data.get("markdown", "")
                        metadata = data.get("metadata", {})
                        title = metadata.get("title", "")
                        description = metadata.get("description", "")

                        log.info(
                            "Firecrawl scrape succeeded",
                            status_code=200,
                            duration_ms=duration_ms,
                            content_length=len(markdown),
                        )
                        return {
                            "markdown": markdown,
                            "title": title,
                            "description": description,
                            "status_code": metadata.get("statusCode"),
                        }

                    log.warning(
                        "Firecrawl API returned non-200 status",
                        status_code=response.status_code,
                        duration_ms=duration_ms,
                    )

                    if response.status_code in RETRYABLE_STATUS_CODES and attempt < retries:
                        await asyncio.sleep(2 ** attempt)
                        continue

                    raise FirecrawlException(
                        f"Firecrawl API scrape failed with status {response.status_code}: {response.text}"
                    )

                except (httpx.RequestError, httpx.TimeoutException) as exc:
                    duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                    log.error(
                        "Firecrawl network error",
                        attempt=attempt,
                        duration_ms=duration_ms,
                        error=str(exc),
                    )
                    if attempt < retries:
                        await asyncio.sleep(2 ** attempt)
                        continue
                    raise FirecrawlException(f"Firecrawl network error: {exc}") from exc

        raise FirecrawlException("Firecrawl scrape retries exhausted.")
