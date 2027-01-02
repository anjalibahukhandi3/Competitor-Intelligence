"""Rules shared by every client of an external provider (AI, search, email)."""

#: HTTP statuses worth retrying: rate limiting and transient server errors.
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


def is_api_key_configured(api_key: str | None) -> bool:
    """Returns False for a missing key or a placeholder from the example files."""
    return bool(api_key and not api_key.lower().startswith(("your_", "replace_with")))


def is_sender_configured(sender: str | None) -> bool:
    """Returns False for a missing address or one from the example files."""
    return bool(sender) and not sender.lower().rstrip(">").endswith(
        ("@yourdomain.com", "@example.com")
    )
