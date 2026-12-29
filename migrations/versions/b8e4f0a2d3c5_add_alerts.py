"""Add alert settings and deliveries

Revision ID: b8e4f0a2d3c5
Revises: a7d3e9f1c2b4
Create Date: 2026-12-29 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b8e4f0a2d3c5'
down_revision: Union[str, Sequence[str], None] = 'a7d3e9f1c2b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add alert_settings and alert_deliveries. Nobody gets alerts until they switch them on."""
    op.create_table(
        'alert_settings',
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('rule', sa.String(20), nullable=False, server_default='prices',
                  comment='Which changes to send: prices | important | all'),
        sa.Column('email_enabled', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('slack_enabled', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('slack_webhook_url', sa.Text(), nullable=True,
                  comment='Secret: anyone who has it can post. Never returned by the API'),
        sa.Column('whatsapp_enabled', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('whatsapp_number', sa.String(20), nullable=True),
    )
    op.create_table(
        'alert_deliveries',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('snapshot_id', sa.String(36),
                  sa.ForeignKey('competitor_snapshots.id', ondelete='CASCADE'), nullable=False),
        sa.Column('channel', sa.String(20), nullable=False, comment='email | slack | whatsapp'),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('snapshot_id', 'channel', name='uq_alert_deliveries_snapshot_channel'),
    )
    op.create_index('ix_alert_deliveries_user_id', 'alert_deliveries', ['user_id'])


def downgrade() -> None:
    """Remove alert settings and deliveries."""
    op.drop_table('alert_deliveries')
    op.drop_table('alert_settings')
