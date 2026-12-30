"""Add profile details and the time of the last password change to users

Revision ID: d4b7e2f9a1c8
Revises: c9f5a1b3e4d6
Create Date: 2026-12-30 10:10:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d4b7e2f9a1c8"
down_revision: Union[str, None] = "c9f5a1b3e4d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("first_name", sa.String(100), nullable=True))
    op.add_column("users", sa.Column("last_name", sa.String(100), nullable=True))
    op.add_column(
        "users",
        sa.Column("company", sa.String(200), nullable=True, comment="Company the user works for"),
    )
    op.add_column(
        "users",
        sa.Column(
            "password_changed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Last password change; older access tokens are rejected",
        ),
    )


def downgrade() -> None:
    for column in ("password_changed_at", "company", "last_name", "first_name"):
        op.drop_column("users", column)
