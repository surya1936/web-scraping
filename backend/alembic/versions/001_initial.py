"""Initial migration - create jobs table

Revision ID: 001_initial
Revises:
Create Date: 2026-05-06

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('url', sa.String(2048), nullable=False),
       sa.Column(
    'status',
    postgresql.ENUM(
    "pending",
    "in_progress",
    "completed",
    "failed",
    name="jobstatus"
),
    nullable=False,
    server_default='pending'
),
        sa.Column('result_path', sa.String(2048), nullable=True),
        sa.Column('scraped_data', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('error', sa.String(1024), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False,
            server_default=sa.func.now()
        ),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False,
            server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_jobs_url'), 'jobs', ['url'], unique=False)
    op.create_index(op.f('ix_jobs_status'), 'jobs', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_jobs_status'), table_name='jobs')
    op.drop_index(op.f('ix_jobs_url'), table_name='jobs')
    op.drop_table('jobs')
op.execute('DROP TYPE IF EXISTS jobstatus CASCADE')