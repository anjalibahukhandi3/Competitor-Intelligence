"""Domain-specific exceptions for AI agent operations and external API integrations."""

from src.exceptions import AIExecutionException


class FirecrawlException(AIExecutionException):
    """Raised when Firecrawl web crawling or scraping API operations fail."""
    pass


class PageNotFoundException(FirecrawlException):
    """Raised when the site says that a page does not exist (404 or 410)."""
    pass


class PageBlockedException(FirecrawlException):
    """Raised when the site turns the crawler away, or shows it a robot check."""


class CrawlerUnavailableException(FirecrawlException):
    """Raised when Firecrawl itself did not do the work, so nothing is known about the site."""


class TavilyException(AIExecutionException):
    """Raised when Tavily search or news retrieval API operations fail."""
    pass


class GeminiException(AIExecutionException):
    """Raised when Google Gemini LLM generation or extraction fails."""
    pass


class GeminiTimeoutException(GeminiException):
    """Raised when Gemini does not answer in time."""


class GeminiQuotaException(GeminiException):
    """Raised when the day's Gemini requests are used up. Retrying helps only the next day."""


class AIConfigurationException(AIExecutionException):
    """Raised for permanent configuration problems (missing or placeholder API keys).

    Unlike FirecrawlException / TavilyException / GeminiException — which can also
    represent transient network or rate-limit failures worth retrying — this
    exception means retrying will never succeed until a human fixes the
    configuration. Celery's ``autoretry_for`` list (see ``src/jobs/common.py``)
    deliberately excludes this type so a bad or missing API key fails fast instead
    of burning through multiple 60-second retries.
    """
    pass
