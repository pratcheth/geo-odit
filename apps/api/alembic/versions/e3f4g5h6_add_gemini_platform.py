"""Add gemini to TrackingPlatform enum.

Revision ID: e3f4g5h6
Revises: d2e3f4g5
Create Date: 2026-04-10
"""

from alembic import op

revision = "e3f4g5h6"
down_revision = "d2e3f4g5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE trackingplatform ADD VALUE IF NOT EXISTS 'gemini'")


def downgrade() -> None:
    # PostgreSQL doesn't support removing enum values; no-op.
    pass
