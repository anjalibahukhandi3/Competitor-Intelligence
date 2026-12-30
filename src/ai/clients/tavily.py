"""Async Tavily Search API client for news, press releases, and Web search."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta, timezone
from typing import Literal

import httpx
import structlog

from src.ai.exceptions import AIConfigurationException, TavilyException
from src.config import settings
from src.core.provider_policy import RETRYABLE_STATUS_CODES, is_api_key_configured

logger = structlog.get_logger(__name__)


class TavilyClient:
    """Async HTTP client for Tavily Search REST API (api.tavily.com)."""

    BASE_URL = "https://api.tavily.com/search"

    def __init__(self, api_key: str | None = None, timeout: float = 30.0) -> None:
        self.api_key = api_key or settings.external.tavily_api_key
        self.timeout = timeout

    async def search(
        self,
        query: str,
        days: int | None = None,
        topic: Literal["general", "news"] = "general",
        max_results: int = 5,
        retries: int = 3,
    ) -> list[dict[str, str]]:
        """Performs a web search via Tavily and returns curated search results.

        Parameters
        ----------
        query : str
            Search query string.
        days : int
            Only return pages published in the last ``days`` days. Leave it out
            for pages that change all the time, such as job lists.
        topic : str
            "news" searches news sites, whose results carry a date.
        max_results : int
            Maximum number of search result items to return.
        retries : int
            Number of retries for transient errors (5xx / 429).

        Returns
        -------
        list[dict[str, str]]
            List of dictionaries containing 'title', 'url', 'content', 'published_date'.
        """
        log = logger.bind(query=query, client="TavilyClient")

        if not is_api_key_configured(self.api_key):
            log.warning("Tavily API key is missing or default placeholder")
            raise AIConfigurationException("Tavily API key is not configured.")

        payload = {
            "query": query,
            "topic": topic,
            "max_results": max_results,
            "search_depth": "advanced",
            "include_answer": False,
        }
        if days is not None:
            oldest = datetime.now(timezone.utc) - timedelta(days=days)
            payload["start_date"] = oldest.date().isoformat()
        headers = {"Authorization": f"Bearer {self.api_key}"}

        start_time = time.perf_counter()
        attempt = 0

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            while attempt < retries:
                attempt += 1
                try:
                    log.info("Requesting Tavily search", attempt=attempt)
                    response = await client.post(self.BASE_URL, json=payload, headers=headers)
                    duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

                    if response.status_code == 200:
                        raw_results = response.json().get("results", [])
                        parsed_items = [
                            {
                                "title": item.get("title", ""),
                                "url": item.get("url", ""),
                                "content": item.get("content", ""),
                                "published_date": item.get("published_date") or "",
                            }
                            for item in raw_results
                        ]

                        log.info(
                            "Tavily search succeeded",
                            status_code=200,
                            duration_ms=duration_ms,
                            results_count=len(parsed_items),
                        )
                        return parsed_items

                    log.warning(
                        "Tavily API returned non-200 status",
                        status_code=response.status_code,
                        duration_ms=duration_ms,
                    )

                    if response.status_code in RETRYABLE_STATUS_CODES and attempt < retries:
                        await asyncio.sleep(2 ** attempt)
                        continue

                    raise TavilyException(
                        f"Tavily API search failed with status {response.status_code}: {response.text}"
                    )

                except (httpx.RequestError, httpx.TimeoutException) as exc:
                    duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                    log.error(
                        "Tavily network error",
                        attempt=attempt,
                        duration_ms=duration_ms,
                        error=str(exc),
                    )
                    if attempt < retries:
                        await asyncio.sleep(2 ** attempt)
                        continue
                    raise TavilyException(f"Tavily network error: {exc}") from exc

        raise TavilyException("Tavily search retries exhausted.")
