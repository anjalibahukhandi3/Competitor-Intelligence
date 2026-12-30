"""Saves pictures of the watched pages and compares them."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path

import structlog

from src.domains.snapshots import pictures
from src.domains.snapshots.models import CompetitorSnapshot
from src.domains.snapshots.pages import CapturedPage, pages_of, store_pages
from src.domains.snapshots.repositories import SnapshotRepository
from src.domains.snapshots.schemas import ComparedPage, PictureReference, SnapshotComparison

logger = structlog.get_logger(__name__)


class PictureService:
    """Keeps a picture of every page and compares it with the one before."""

    def __init__(self, snapshot_repository: SnapshotRepository) -> None:
        self.snapshot_repo = snapshot_repository

    async def save_pictures(self, snapshot_id: str, picture_urls: dict[str, str]) -> None:
        """Downloads the pictures a snapshot does not have yet and marks what changed."""
        snapshot = await self.snapshot_repo.get_by_id(snapshot_id)
        if snapshot is None:
            return
        pages = pages_of(snapshot)
        if all(page.picture for page in pages):
            return
        earlier = await self.snapshot_repo.get_previous(snapshot)
        before = {page.url: page for page in pages_of(earlier)} if earlier else {}
        store_pages(
            snapshot,
            [
                await self._add_picture(
                    page, before.get(page.url), picture_urls.get(page.url),
                    snapshot.competitor_id, f"{snapshot_id}-{index}.webp",
                )
                for index, page in enumerate(pages)
            ],
        )
        await self.snapshot_repo.db.commit()

    @staticmethod
    async def _add_picture(
        page: CapturedPage, before: CapturedPage | None, url: str | None, competitor_id: str, name: str
    ) -> CapturedPage:
        if page.picture:
            return page
        unchanged = before is not None and before.content == page.content
        if url is None:
            # Not photographed this time. The last picture still shows this text.
            return replace(page, picture=before.picture) if before and unchanged else page
        try:
            data = await pictures.download_picture(url)
            await asyncio.to_thread(pictures.store_picture, data, competitor_id, name)
            areas = None
            if before and before.picture and not unchanged:
                areas = await asyncio.to_thread(
                    pictures.find_changed_areas,
                    pictures.picture_path(competitor_id, before.picture),
                    pictures.picture_path(competitor_id, name),
                )
        except Exception as exc:  # noqa: BLE001 - one bad picture must not cost the others
            logger.warning("Picture could not be saved", page_url=page.url, error=type(exc).__name__)
            return page
        return replace(page, picture=name, areas=areas)

    async def get_comparison(self, snapshot_id: str, user_id: str) -> SnapshotComparison:
        """Returns a check's pages next to the same pages one check earlier."""
        snapshot = await self._get_owned(snapshot_id, user_id)
        earlier = await self.snapshot_repo.get_previous(snapshot)
        before = {page.url: (i, page) for i, page in enumerate(pages_of(earlier))} if earlier else {}
        compared = []
        for index, page in enumerate(pages_of(snapshot)):
            old_index, old = before.get(page.url, (None, None))
            areas = page.areas or {}
            compared.append(
                ComparedPage(
                    label=page.label,
                    url=page.url,
                    changed=bool(old and old.content is not None and old.content != page.content),
                    before=PictureReference(snapshot_id=earlier.id, page=old_index)
                    if old and old.picture else None,
                    after=PictureReference(snapshot_id=snapshot.id, page=index) if page.picture else None,
                    before_areas=areas.get("before", []),
                    after_areas=areas.get("after", []),
                )
            )
        # Changed pages first; the order is otherwise the user's own.
        compared.sort(key=lambda page: not page.changed)
        return SnapshotComparison(
            snapshot_id=snapshot.id,
            taken_at=snapshot.created_at,
            compared_with=earlier.created_at if earlier else None,
            pages=compared,
        )

    async def get_picture_path(self, snapshot_id: str, page_index: int, user_id: str) -> Path:
        """Returns the file of one page's picture."""
        snapshot = await self._get_owned(snapshot_id, user_id)
        pages = pages_of(snapshot)
        name = pages[page_index].picture if page_index < len(pages) else None
        path = pictures.picture_path(snapshot.competitor_id, name) if name else None
        if path is None or not path.is_file():
            raise ValueError("Picture not found")
        return path

    async def _get_owned(self, snapshot_id: str, user_id: str) -> CompetitorSnapshot:
        snapshot = await self.snapshot_repo.get_by_id(snapshot_id)
        if snapshot is None or snapshot.competitor.user_id != user_id:
            raise ValueError("Snapshot not found")
        return snapshot
