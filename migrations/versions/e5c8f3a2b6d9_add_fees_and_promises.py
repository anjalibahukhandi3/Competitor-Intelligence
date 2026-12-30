"""Add fee readings and promise checks

Revision ID: e5c8f3a2b6d9
Revises: d4b7e2f9a1c8
Create Date: 2026-12-30 18:30:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e5c8f3a2b6d9"
down_revision: Union[str, None] = "d4b7e2f9a1c8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _state_columns() -> list[sa.Column]:
    return [
        sa.Column(
            "competitor_id",
            sa.String(36),
            sa.ForeignKey("competitors.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="idle"),
        sa.Column("error", sa.Text(), nullable=True, comment="Plain sentence for the user"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "fee_readings",
        *_state_columns(),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pages", sa.JSON(), nullable=True, comment="Pages asked for: url, label, read, shortened"),
        sa.Column("fees", sa.JSON(), nullable=True, comment="Fees whose quote was found on a page"),
        sa.Column(
            "left_out",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Fees dropped for lack of proof",
        ),
    )
    op.create_table(
        "promise_checks",
        *_state_columns(),
        sa.Column("app_store_url", sa.String(200), nullable=True),
        sa.Column("app_name", sa.String(300), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "rating", sa.Float(), nullable=True, comment="Average rating in that country's App Store"
        ),
        sa.Column("reviews_read", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reviews_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviews_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "promises",
            sa.JSON(),
            nullable=True,
            comment="Claims with counts and a few reviews, without names",
        ),
    )


def downgrade() -> None:
    op.drop_table("promise_checks")
    op.drop_table("fee_readings")
