"""Async Firecrawl API client for web scraping and content extraction."""

from __future__ import annotations

import asyncio
import time
import httpx
import structlog

from src.ai.exceptions import AIConfigurationException, FirecrawlException, PageNotFoundException
from src.config import settings
from src.core.provider_policy import RETRYABLE_STATUS_CODES, is_api_key_configured

logger = structlog.get_logger(__name__)


class FirecrawlClient:
    """Async HTTP client for Firecrawl REST API (api.firecrawl.dev)."""

    BASE_URL = "https://api.firecrawl.dev/v2"

    def __init__(self, api_key: str | None = None, timeout: float = 30.0) -> None:
        self.api_key = api_key or settings.external.firecrawl_api_key
        self.timeout = timeout

    async def scrape(self, url: str, retries: int = 3) -> dict[str, str]:
        """Scrapes a URL and returns its markdown content and page metadata.

        Parameters
        ----------
        url : str
            The website URL to scrape.
        retries : int
            Number of retries for transient errors (5xx / 429).

        Returns
        -------
        dict[str, str]
            Dictionary containing 'markdown', 'title' and 'description'.

        Raises
        ------
        PageNotFoundException
            The site answered that the page does not exist.
        FirecrawlException
            The page could not be read, or came back without usable content.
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
            "maxAge": 0,
            "onlyMainContent": False,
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
                        try:
                            body = response.json()
                            data = body.get("data") or {}
                            metadata = data.get("metadata") or {}
                            markdown = data.get("markdown")
                            status = int(metadata.get("statusCode") or 200)
                            if status in (404, 410):
                                raise PageNotFoundException(f"Page does not exist (origin status {status})")
                            if (body.get("success") is False or status >= 400
                                    or metadata.get("error") or not isinstance(markdown, str)
                                    or not markdown.strip()):
                                raise FirecrawlException(f"No usable page content (origin status {status})")
                        except (AttributeError, ValueError, TypeError) as exc:
                            raise FirecrawlException("Malformed scrape response") from exc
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
                        f"Firecrawl API scrape failed with status {response.status_code}"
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
