"""Files kept for a competitor outside the database."""

from pathlib import Path

from src.domains.snapshots.pictures import delete_pictures


def delete_competitor_files(competitor_ids: list[str], pdf_paths: list[str]) -> None:
    """Removes the page pictures and report PDFs of deleted competitors."""
    for competitor_id in competitor_ids:
        delete_pictures(competitor_id)
    for path in pdf_paths:
        Path(path).unlink(missing_ok=True)
