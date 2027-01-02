"""Record when pages were really read, and which ones could not be

Revision ID: b6d2f8a4c9e1
Revises: a7d3e9b1c5f4
Create Date: 2027-01-02 19:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b6d2f8a4c9e1"
down_revision: Union[str, None] = "a7d3e9b1c5f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "competitors",
        sa.Column(
            "last_read_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When a check last got content from at least one page",
        ),
    )
    op.add_column(
        "competitors",
        sa.Column(
            "page_problems",
            sa.JSON(none_as_null=True),
            nullable=True,
            comment="Pages the latest check could not read as [{url, reason, since}]",
        ),
    )
    # Saved pages are the only proof of earlier successful checks.
    op.execute(
        "UPDATE competitors SET last_read_at = latest.at FROM ("
        "SELECT competitor_id, max(created_at) AS at FROM competitor_snapshots GROUP BY competitor_id"
        ") AS latest WHERE latest.competitor_id = competitors.id"
    )


def downgrade() -> None:
    op.drop_column("competitors", "page_problems")
    op.drop_column("competitors", "last_read_at")
