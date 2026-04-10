"""Add mention_summary column to brand_mentions.

Revision ID: f4g5h6i7
Revises: e3f4g5h6
Create Date: 2026-04-10
"""

from alembic import op
import sqlalchemy as sa

revision = "f4g5h6i7"
down_revision = "e3f4g5h6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "brand_mentions",
        sa.Column("mention_summary", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("brand_mentions", "mention_summary")
