"""Add source_url column to competitor_snapshots table

Revision ID: e5b7c9d1f2a6
Revises: d2a4f6e8c1b3
Create Date: 2026-12-28 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5b7c9d1f2a6'
down_revision: Union[str, Sequence[str], None] = 'd2a4f6e8c1b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add source_url and fill it in from each competitor's current website."""
    op.add_column(
        'competitor_snapshots',
        sa.Column(
            'source_url',
            sa.Text(),
            nullable=True,
            comment='Competitor website address this snapshot was taken from',
        ),
    )
    op.execute(
        """
        UPDATE competitor_snapshots AS s
        SET source_url = rtrim(c.website, '/')
        FROM competitors AS c
        WHERE c.id = s.competitor_id
        """
    )


def downgrade() -> None:
    """Remove source_url column from competitor_snapshots table."""
    op.drop_column('competitor_snapshots', 'source_url')
