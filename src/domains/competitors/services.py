"""Competitor service layer containing domain business logic and ownership checks."""

import asyncio

from src.config import settings
from src.core.usage import UsageLimitException
from src.domains.competitors.models import Competitor
from src.domains.competitors.repositories import CompetitorRepository
from src.domains.competitors.schemas import (
    CompetitorCreate,
    CompetitorListResponse,
    CompetitorResponse,
    CompetitorUpdate,
)
from src.domains.competitors.watching import default_pages
from src.domains.competitors.files import delete_competitor_files
from src.domains.reports.repositories import ReportRepository

#: Fields that null empties. For the others it means "leave as it is".
CLEARABLE_FIELDS = frozenset({"industry", "country", "description", "watched_pages"})


class CompetitorService:
    """Service managing competitor tracking business logic and tenant isolation."""

    def __init__(self, repository: CompetitorRepository) -> None:
        self.repository = repository

    async def create_competitor(
        self, user_id: str, data: CompetitorCreate
    ) -> Competitor:
        """Registers a new competitor profile for a user after duplicate validation."""
        if await self.repository.exists_for_user(user_id, data.company_name):
            raise ValueError("Competitor already exists")
        limit = settings.usage.max_competitors
        if limit and await self.repository.count_before_adding(user_id) >= limit:
            raise UsageLimitException(
                f"You can track up to {limit} companies. Delete one to add another."
            )

        competitor = Competitor(
            user_id=user_id,
            company_name=data.company_name,
            website=str(data.website),
            industry=data.industry,
            country=data.country,
            description=data.description,
            is_own_company=data.is_own_company,
        )
        if data.is_own_company:
            await self.repository.clear_own_company(user_id)
        return await self.repository.create(competitor)

    async def get_competitor(self, competitor_id: str, user_id: str) -> Competitor:
        """Retrieves a single competitor and enforces user ownership validation."""
        competitor = await self.repository.get_by_id(competitor_id)
        if not competitor:
            raise ValueError("Competitor not found")

        if competitor.user_id != user_id:
            raise ValueError("Access denied")

        return competitor

    async def list_competitors(
        self, user_id: str, page: int = 1, page_size: int = 10
    ) -> CompetitorListResponse:
        """Retrieves a paginated list of competitors belonging to a user."""
        offset = (page - 1) * page_size
        items = await self.repository.get_by_user_paginated(
            user_id, offset=offset, limit=page_size
        )
        total = await self.repository.count_by_user(user_id)

        response_items = [
            CompetitorResponse.model_validate(item) for item in items
        ]
        return CompetitorListResponse(
            items=response_items,
            total=total,
            page=page,
            page_size=page_size,
        )

    async def update_competitor(
        self, competitor_id: str, user_id: str, data: CompetitorUpdate
    ) -> Competitor:
        """Updates fields on an existing competitor after verifying ownership."""
        competitor = await self.get_competitor(competitor_id, user_id)

        update_data = {
            key: value
            for key, value in data.model_dump(exclude_unset=True).items()
            if value is not None or key in CLEARABLE_FIELDS
        }
        if "website" in update_data and update_data["website"] is not None:
            update_data["website"] = str(update_data["website"])

        if update_data.get("is_own_company"):
            await self.repository.clear_own_company(user_id)

        website = update_data.get("website", competitor.website)
        pages = update_data.get("watched_pages", competitor.watched_pages)
        if pages:
            old_site, new_site = competitor.website.rstrip("/"), website.rstrip("/")
            if "watched_pages" not in update_data and new_site != old_site:
                # Chosen pages move along when the website gets a new address.
                pages = [
                    {**page, "url": new_site + page["url"].removeprefix(old_site)}
                    if page["url"] == old_site or page["url"].startswith(f"{old_site}/")
                    else page
                    for page in pages
                ]
            # The defaults are not stored, so they keep following the website.
            update_data["watched_pages"] = None if pages == default_pages(website) else pages

        for key, value in update_data.items():
            setattr(competitor, key, value)

        return await self.repository.update(competitor)

    async def delete_competitor(self, competitor_id: str, user_id: str) -> bool:
        """Deletes a competitor profile after verifying ownership."""
        competitor = await self.get_competitor(competitor_id, user_id)
        pdf_paths = await ReportRepository(self.repository.db).get_pdf_paths([competitor_id])
        await self.repository.delete(competitor)
        await asyncio.to_thread(delete_competitor_files, [competitor_id], pdf_paths)
        return True
