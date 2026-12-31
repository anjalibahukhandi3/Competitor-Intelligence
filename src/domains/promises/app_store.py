"""Reads an app's public reviews from Apple. No key is needed."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit

import httpx
import structlog

from src.exceptions import AppException

logger = structlog.get_logger(__name__)

APPLE = "https://itunes.apple.com"
#: Apple gives 50 reviews a page.
MAX_REVIEW_PAGES = 4
_APP_PATH = re.compile(r"^/(?:([a-z]{2})/)?app/(?:[^/]+/)?id(\d{5,15})/?$", re.IGNORECASE)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_LONG_NUMBER = re.compile(r"\+?\d(?:[\s-]?\d){7,}")


@dataclass(frozen=True)
class AppAddress:
    """An app in one country's App Store."""

    country: str
    app_id: str

    @classmethod
    def parse(cls, url: str) -> AppAddress | None:
        """Reads an apps.apple.com address; None for anything else."""
        try:
            parts = urlsplit(url.strip())
            host = parts.hostname
        except ValueError:
            return None
        match = _APP_PATH.match(parts.path)
        if parts.scheme != "https" or host != "apps.apple.com" or not match:
            return None
        return cls(country=(match.group(1) or "us").lower(), app_id=match.group(2))

    @property
    def url(self) -> str:
        return f"https://apps.apple.com/{self.country}/app/id{self.app_id}"


@dataclass(frozen=True)
class Review:
    """One review without its author."""

    id: str
    stars: int
    text: str
    date: datetime | None


@dataclass(frozen=True)
class AppReviews:
    """The newest reviews of an app and its overall rating."""

    name: str | None
    rating: float | None
    reviews: list[Review]


def _label(entry: dict, name: str) -> str:
    value = entry.get(name)
    return str(value.get("label") or "") if isinstance(value, dict) else ""


def without_contacts(text: str) -> str:
    """Hides addresses and long numbers that reviewers write into their reviews."""
    return _LONG_NUMBER.sub("[number]", _EMAIL.sub("[email]", text))


def read_entries(body: object) -> list[Review]:
    """Reads the reviews of one page of the feed."""
    feed = body.get("feed") if isinstance(body, dict) else None
    entries = feed.get("entry") if isinstance(feed, dict) else None
    if isinstance(entries, dict):  # Apple sends a single review without a list.
        entries = [entries]
    reviews = []
    for entry in entries or []:
        stars = _label(entry, "im:rating") if isinstance(entry, dict) else ""
        if stars not in {"1", "2", "3", "4", "5"}:  # The first entry can be the app itself.
            continue
        text = ". ".join(part for part in (_label(entry, "title"), _label(entry, "content")) if part)
        try:
            date = datetime.fromisoformat(_label(entry, "updated"))
        except ValueError:
            date = None
        if date and date.tzinfo is None:
            date = None
        reviews.append(
            Review(id=_label(entry, "id"), stars=int(stars), text=without_contacts(text), date=date)
        )
    return reviews


class AppStoreClient:
    """Async client for Apple's public review feed and app lookup."""

    def __init__(self, timeout: float = 20.0) -> None:
        self.timeout = timeout

    async def read(self, app: AppAddress) -> AppReviews:
        """Returns the newest reviews. Raises ``AppException`` when there are none."""
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            details = await self._details(client, app)
            reviews: dict[str, Review] = {}
            for page in range(1, MAX_REVIEW_PAGES + 1):
                address = (
                    f"{APPLE}/{app.country}/rss/customerreviews/id={app.app_id}"
                    f"/sortBy=mostRecent/page={page}/json"
                )
                try:
                    response = await client.get(address)
                    response.raise_for_status()
                    found = read_entries(response.json())
                except (httpx.HTTPError, ValueError) as exc:
                    logger.warning("App reviews could not be read", page=page, error=str(exc))
                    if page == 1:
                        raise AppException(
                            "Apple did not return the reviews. Check the App Store address or try again later."
                        ) from exc
                    break
                new = {review.id: review for review in found if review.id not in reviews}
                if not new:
                    break
                reviews.update(new)
        if not reviews:
            # Apple's list is empty for every app at times, also for apps with many reviews.
            if details.get("userRatingCount"):
                raise AppException("Apple is not showing this app's reviews at the moment. Please try again later.")
            raise AppException("Apple lists no written reviews for this app in this country.")
        rating = details.get("averageUserRating")
        return AppReviews(
            name=details.get("trackName"),
            rating=round(float(rating), 1) if isinstance(rating, int | float) and rating else None,
            reviews=list(reviews.values()),
        )

    @staticmethod
    async def _details(client: httpx.AsyncClient, app: AppAddress) -> dict:
        """Returns the app's name and rating, or {} when Apple does not give them."""
        try:
            response = await client.get(
                f"{APPLE}/lookup", params={"id": app.app_id, "country": app.country}
            )
            response.raise_for_status()
            return (response.json().get("results") or [{}])[0]
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            logger.warning("App details could not be read", error=str(exc))
            return {}
