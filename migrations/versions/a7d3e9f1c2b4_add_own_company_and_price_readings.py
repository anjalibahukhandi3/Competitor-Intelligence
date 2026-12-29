"""Add the user's own company and the price history

Prices found by finished reports become the start of the history.

Revision ID: a7d3e9f1c2b4
Revises: f2c8d4a6b1e7
Create Date: 2026-12-29 00:00:00.000000

"""
import json
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7d3e9f1c2b4'
down_revision: Union[str, Sequence[str], None] = 'f2c8d4a6b1e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add competitors.is_own_company and price_readings, filled from reports."""
    op.add_column(
        'competitors',
        sa.Column(
            'is_own_company', sa.Boolean(), nullable=False, server_default='false',
            comment="True for the user's own company, shown first in comparisons",
        ),
    )
    # At most one per account.
    op.create_index(
        'uq_competitors_own_company', 'competitors', ['user_id'], unique=True,
        postgresql_where=sa.text('is_own_company'),
    )
    readings = op.create_table(
        'price_readings',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('competitor_id', sa.String(36),
                  sa.ForeignKey('competitors.id', ondelete='CASCADE'), nullable=False),
        sa.Column('snapshot_id', sa.String(36),
                  sa.ForeignKey('competitor_snapshots.id', ondelete='SET NULL'), nullable=True),
        sa.Column('page_hash', sa.String(64), nullable=True,
                  comment='SHA256 of the pricing page text; empty for readings from reports'),
        sa.Column('source_url', sa.Text(), nullable=True),
        sa.Column('tiers', sa.JSON(), nullable=False,
                  comment='Plans as shown: tier_name, price, billing_cycle, key_features'),
        sa.Column('captured_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_price_readings_competitor_captured', 'price_readings', ['competitor_id', 'captured_at'])
    op.create_index('ix_price_readings_snapshot_id', 'price_readings', ['snapshot_id'])

    reports = op.get_bind().execute(sa.text(
        "SELECT competitor_id, raw_ai_response, created_at FROM reports "
        "WHERE status = 'completed' AND raw_ai_response IS NOT NULL"
    ))
    rows = []
    for competitor_id, raw, created_at in reports:
        try:
            pricing = json.loads(raw).get('pricing') or {}
            tiers = [t for t in pricing.get('tiers') or [] if isinstance(t, dict)]
            urls = pricing.get('source_urls') or [None]
        except (ValueError, AttributeError):
            continue
        if tiers:
            rows.append({
                'id': str(uuid.uuid4()), 'competitor_id': competitor_id, 'source_url': urls[0],
                'tiers': tiers, 'captured_at': created_at,
            })
    if rows:
        op.bulk_insert(readings, rows)


def downgrade() -> None:
    """Remove the price history and the own company mark."""
    op.drop_table('price_readings')
    op.drop_index('uq_competitors_own_company', table_name='competitors')
    op.drop_column('competitors', 'is_own_company')
