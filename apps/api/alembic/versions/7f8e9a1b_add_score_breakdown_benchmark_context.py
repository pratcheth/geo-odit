"""add score_breakdown and benchmark_context

Revision ID: 7f8e9a1b
Revises: 6a5224c1019b
Create Date: 2026-04-03 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7f8e9a1b'
down_revision: Union[str, None] = '6a5224c1019b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('audits', sa.Column('score_breakdown', sa.JSON(), nullable=True))
    op.add_column('audits', sa.Column('benchmark_context', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('audits', 'benchmark_context')
    op.drop_column('audits', 'score_breakdown')
