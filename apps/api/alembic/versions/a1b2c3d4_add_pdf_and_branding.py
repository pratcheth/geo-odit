"""add pdf_path, branding_overrides, branding_settings

Revision ID: a1b2c3d4
Revises: 7f8e9a1b
Create Date: 2026-04-06 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from app.models.base import UUIDType


revision: str = 'a1b2c3d4'
down_revision: Union[str, None] = '7f8e9a1b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('audits', sa.Column('pdf_path', sa.String(512), nullable=True))
    op.add_column('projects', sa.Column('branding_overrides', sa.JSON(), nullable=True))
    op.create_table(
        'branding_settings',
        sa.Column('id', UUIDType(), primary_key=True),
        sa.Column('user_id', UUIDType(), sa.ForeignKey('users.id'), unique=True, nullable=False, index=True),
        sa.Column('company_name', sa.String(255), nullable=True),
        sa.Column('logo_path', sa.String(512), nullable=True),
        sa.Column('primary_color', sa.String(7), nullable=True),
        sa.Column('footer_text', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('branding_settings')
    op.drop_column('projects', 'branding_overrides')
    op.drop_column('audits', 'pdf_path')
