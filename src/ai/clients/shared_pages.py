"""Reads each page once per report, however many agents need it."""

from __future__ import annotations

import asyncio

from src.ai.clients.firecrawl import FirecrawlClient


class SharedPages:
    """Stands in for ``FirecrawlClient`` and remembers the pages of one report."""

    def __init__(self, client: FirecrawlClient | None = None) -> None:
        self._client = client or FirecrawlClient()
        self._reads: dict[str, asyncio.Task[dict[str, str]]] = {}

    async def scrape(self, url: str) -> dict[str, str]:
        """Returns the page, waiting for a read that is already under way."""
        key = url.rstrip("/")
        if key not in self._reads:
            self._reads[key] = asyncio.create_task(self._client.scrape(url))
        return await asyncio.shield(self._reads[key])
