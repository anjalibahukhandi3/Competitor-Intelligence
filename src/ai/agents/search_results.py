"""Leaves out search results that make poor or unsuitable sources."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

#: Pages that collect many stories, so the date and text belong to different ones.
_COLLECTION = re.compile(r"/(topics?|tags?|category|categories|author|search)(/|$)", re.IGNORECASE)
#: Personal pages: their addresses hold a person's name.
_PERSONAL = re.compile(r"^/(posts|in|pulse|feed)(/|$)", re.IGNORECASE)
#: Social posts, which anyone can write.
_SOCIAL = ("youtube.com", "youtu.be", "instagram.com", "facebook.com", "x.com", "twitter.com", "tiktok.com", "reddit.com")
#: Share price pages: their date is today's, whatever the text is about.
_SHARE_PRICE = re.compile(r"/(equities|quotes?)/", re.IGNORECASE)


def usable_results(results: list[dict[str, str]]) -> list[dict[str, str]]:
    """Returns the results without collections of stories, share price pages, social posts and personal LinkedIn pages."""
    return [row for row in results if _is_usable(row.get("url") or "")]


def _is_usable(address: str) -> bool:
    try:
        parts = urlsplit(address)
        host = parts.hostname or ""
    except ValueError:
        return False
    if (host == "linkedin.com" or host.endswith(".linkedin.com")) and _PERSONAL.search(parts.path):
        return False
    if any(host == site or host.endswith(f".{site}") for site in _SOCIAL):
        return False
    return not (_COLLECTION.search(parts.path) or _SHARE_PRICE.search(parts.path))
