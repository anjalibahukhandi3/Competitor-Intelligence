"""Rules shared by every client of an external provider (AI, search, email)."""

#: HTTP statuses worth retrying: rate limiting and transient server errors.
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


def is_api_key_configured(api_key: str | None) -> bool:
    """Returns False for a missing key or a ``your_...`` placeholder."""
    return bool(api_key and not api_key.startswith("your_"))
