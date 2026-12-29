"""Choose which pages to watch and how often

Revision ID: c9f5a1b3e4d6
Revises: b8e4f0a2d3c5
Create Date: 2026-12-29 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c9f5a1b3e4d6'
down_revision: Union[str, Sequence[str], None] = 'b8e4f0a2d3c5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Existing competitors keep their homepage and pricing page, once a day."""
    op.add_column('competitors', sa.Column(
        'watched_pages', sa.JSON(none_as_null=True), nullable=True,
        comment='Pages to check as [{url, label, kind}]; empty means homepage and /pricing',
    ))
    op.add_column('competitors', sa.Column(
        'check_every_hours', sa.Integer(), nullable=False, server_default='24',
        comment='Hours between automatic checks',
    ))
    op.add_column('competitors', sa.Column(
        'last_checked_at', sa.DateTime(timezone=True), nullable=True,
        comment='When the latest check was queued or started',
    ))
    op.add_column('competitor_snapshots', sa.Column(
        'pages', sa.JSON(none_as_null=True), nullable=True,
        comment='Pages of this check with their pictures; see src/domains/snapshots/pages.py',
    ))


def downgrade() -> None:
    """Go back to the homepage and pricing page, once a day."""
    op.drop_column('competitor_snapshots', 'pages')
    op.drop_column('competitors', 'last_checked_at')
    op.drop_column('competitors', 'check_every_hours')
    op.drop_column('competitors', 'watched_pages')
