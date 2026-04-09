"""add failed_agents to audits

Revision ID: b2c3d4e5
Revises: a1b2c3d4
Create Date: 2026-04-08 09:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b2c3d4e5'
down_revision: Union[str, None] = 'a1b2c3d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('audits', sa.Column('failed_agents', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('audits', 'failed_agents')
