"""add site_audits table and site_audit_id/role to audits

Revision ID: c1d2e3f4
Revises: b2c3d4e5
Create Date: 2026-04-09 17:00:00.000000

Introduces the `site_audits` parent entity for multi-page and competitor
comparison runs, plus `site_audit_id` + `role` columns on `audits` so each
child audit can link back to its parent and carry its role in the comparison.

Existing standalone audits are untouched — they get the default `role='single'`
via the server default and `site_audit_id=NULL`.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from app.models.base import UUIDType


revision: str = 'c1d2e3f4'
down_revision: Union[str, None] = 'b2c3d4e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'site_audits',
        sa.Column('id', UUIDType(), nullable=False),
        sa.Column('user_id', UUIDType(), nullable=False),
        sa.Column('project_id', UUIDType(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column(
            'audit_type',
            sa.Enum('multi_page', 'competitor_comparison', name='siteaudittype'),
            nullable=False,
        ),
        sa.Column('seed_url', sa.String(length=2048), nullable=False),
        sa.Column(
            'status',
            sa.Enum('pending', 'running', 'completed', 'failed', name='siteauditstatus'),
            nullable=False,
            server_default='pending',
        ),
        sa.Column('max_pages', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('aggregate_scores', sa.JSON(), nullable=True),
        sa.Column('pdf_path', sa.String(length=512), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_site_audit_project_created', 'site_audits', ['project_id', 'created_at']
    )
    op.create_index(
        'ix_site_audit_user_created', 'site_audits', ['user_id', 'created_at']
    )

    # Add parent FK and role to existing audits table
    op.add_column(
        'audits',
        sa.Column('site_audit_id', UUIDType(), nullable=True),
    )
    op.add_column(
        'audits',
        sa.Column('role', sa.String(length=16), nullable=False, server_default='single'),
    )
    op.create_foreign_key(
        'fk_audits_site_audit_id',
        'audits',
        'site_audits',
        ['site_audit_id'],
        ['id'],
        ondelete='CASCADE',
    )
    op.create_index('ix_audit_site_audit', 'audits', ['site_audit_id'])


def downgrade() -> None:
    op.drop_index('ix_audit_site_audit', table_name='audits')
    op.drop_constraint('fk_audits_site_audit_id', 'audits', type_='foreignkey')
    op.drop_column('audits', 'role')
    op.drop_column('audits', 'site_audit_id')

    op.drop_index('ix_site_audit_user_created', table_name='site_audits')
    op.drop_index('ix_site_audit_project_created', table_name='site_audits')
    op.drop_table('site_audits')

    # Drop enum types explicitly (PostgreSQL only — SQLite ignores)
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        sa.Enum(name='siteauditstatus').drop(bind, checkfirst=True)
        sa.Enum(name='siteaudittype').drop(bind, checkfirst=True)
