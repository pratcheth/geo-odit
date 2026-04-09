"""add brand tracking tables

Revision ID: d2e3f4g5
Revises: c1d2e3f4
Create Date: 2026-04-09 20:00:00.000000

Introduces three tables for the brand tracking feature (Phase 3 of the
SaaS roadmap):

- brand_trackers: user-configured monitoring jobs (brand + competitors +
  prompts + platforms + frequency). Indexed by (enabled, next_run_at) for
  the dispatcher beat task.
- brand_tracking_snapshots: one execution of a tracker. Stores aggregate
  SoV / citation rate / sentiment / cost and per-platform breakdown.
- brand_mentions: one (prompt × platform) result. Records whether the
  brand was found, position, citation URL, sentiment, competitors
  mentioned, and the raw excerpt.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from app.models.base import UUIDType


revision: str = 'd2e3f4g5'
down_revision: Union[str, None] = 'c1d2e3f4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # brand_trackers
    op.create_table(
        'brand_trackers',
        sa.Column('id', UUIDType(), nullable=False),
        sa.Column('user_id', UUIDType(), nullable=False),
        sa.Column('project_id', UUIDType(), nullable=False),
        sa.Column('brand_name', sa.String(length=255), nullable=False),
        sa.Column('competitors', sa.JSON(), nullable=False),
        sa.Column('prompts', sa.JSON(), nullable=False),
        sa.Column('platforms', sa.JSON(), nullable=False),
        sa.Column(
            'frequency',
            sa.Enum('weekly', 'daily', name='trackingfrequency'),
            nullable=False,
            server_default='weekly',
        ),
        sa.Column('enabled', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('next_run_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_run_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_brand_tracker_project_created', 'brand_trackers', ['project_id', 'created_at']
    )
    op.create_index(
        'ix_brand_tracker_user_created', 'brand_trackers', ['user_id', 'created_at']
    )
    op.create_index(
        'ix_brand_tracker_enabled_next_run', 'brand_trackers', ['enabled', 'next_run_at']
    )

    # brand_tracking_snapshots
    op.create_table(
        'brand_tracking_snapshots',
        sa.Column('id', UUIDType(), nullable=False),
        sa.Column('tracker_id', UUIDType(), nullable=False),
        sa.Column('captured_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            'status',
            sa.Enum('pending', 'running', 'completed', 'failed', name='trackerstatus'),
            nullable=False,
            server_default='pending',
        ),
        sa.Column('share_of_voice', sa.Float(), nullable=True),
        sa.Column('citation_rate', sa.Float(), nullable=True),
        sa.Column('avg_position', sa.Float(), nullable=True),
        sa.Column('sentiment_score', sa.Float(), nullable=True),
        sa.Column('total_queries', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('successful_queries', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('cost_usd', sa.Numeric(10, 6), nullable=False, server_default='0'),
        sa.Column('results', sa.JSON(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['tracker_id'], ['brand_trackers.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_snapshot_tracker_captured',
        'brand_tracking_snapshots',
        ['tracker_id', 'captured_at'],
    )

    # brand_mentions
    op.create_table(
        'brand_mentions',
        sa.Column('id', UUIDType(), nullable=False),
        sa.Column('snapshot_id', UUIDType(), nullable=False),
        sa.Column('prompt', sa.Text(), nullable=False),
        sa.Column(
            'platform',
            sa.Enum('perplexity', 'claude', 'openai', name='trackingplatform'),
            nullable=False,
        ),
        sa.Column('was_mentioned', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('position', sa.Integer(), nullable=True),
        sa.Column('citation_url', sa.String(length=2048), nullable=True),
        sa.Column('sentiment', sa.Float(), nullable=True),
        sa.Column('competitors_mentioned', sa.JSON(), nullable=False),
        sa.Column('raw_response_excerpt', sa.Text(), nullable=True),
        sa.Column('api_cost_usd', sa.Numeric(10, 6), nullable=False, server_default='0'),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['snapshot_id'], ['brand_tracking_snapshots.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_mention_snapshot', 'brand_mentions', ['snapshot_id'])


def downgrade() -> None:
    op.drop_index('ix_mention_snapshot', table_name='brand_mentions')
    op.drop_table('brand_mentions')

    op.drop_index('ix_snapshot_tracker_captured', table_name='brand_tracking_snapshots')
    op.drop_table('brand_tracking_snapshots')

    op.drop_index('ix_brand_tracker_enabled_next_run', table_name='brand_trackers')
    op.drop_index('ix_brand_tracker_user_created', table_name='brand_trackers')
    op.drop_index('ix_brand_tracker_project_created', table_name='brand_trackers')
    op.drop_table('brand_trackers')

    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        sa.Enum(name='trackingplatform').drop(bind, checkfirst=True)
        sa.Enum(name='trackerstatus').drop(bind, checkfirst=True)
        sa.Enum(name='trackingfrequency').drop(bind, checkfirst=True)
