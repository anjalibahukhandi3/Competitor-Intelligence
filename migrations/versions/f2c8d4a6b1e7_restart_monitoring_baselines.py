"""Restart monitoring baselines after the crawl settings changed

Pages are now read in full (menus and footers included). Older snapshots hold
the main content only, so comparing them with a new one would report changes
that never happened. Clearing ``source_url`` keeps every snapshot in the
timeline and makes the next check start a new baseline.

Revision ID: f2c8d4a6b1e7
Revises: e5b7c9d1f2a6
Create Date: 2026-12-28 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f2c8d4a6b1e7'
down_revision: Union[str, Sequence[str], None] = 'e5b7c9d1f2a6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Mark existing snapshots as not comparable with new ones."""
    op.execute("UPDATE competitor_snapshots SET source_url = NULL")


def downgrade() -> None:
    """Fill the addresses in again from each competitor's current website."""
    op.execute(
        """
        UPDATE competitor_snapshots AS s
        SET source_url = rtrim(c.website, '/')
        FROM competitors AS c
        WHERE c.id = s.competitor_id AND s.source_url IS NULL
        """
    )
