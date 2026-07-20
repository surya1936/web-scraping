"""Multi-client support - per-client job attribution and webhook callbacks

Revision ID: 002_multi_client
Revises: 001_initial
Create Date: 2026-07-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "002_multi_client"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("client_name", sa.String(255), nullable=True))
    op.add_column("jobs", sa.Column("callback_url", sa.String(2048), nullable=True))
    op.add_column(
        "jobs",
        sa.Column("callback_delivered", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.add_column("jobs", sa.Column("callback_last_error", sa.String(512), nullable=True))
    op.create_index(op.f("ix_jobs_client_name"), "jobs", ["client_name"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_jobs_client_name"), table_name="jobs")
    op.drop_column("jobs", "callback_last_error")
    op.drop_column("jobs", "callback_delivered")
    op.drop_column("jobs", "callback_url")
    op.drop_column("jobs", "client_name")
