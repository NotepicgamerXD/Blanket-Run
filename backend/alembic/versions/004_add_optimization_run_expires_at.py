"""Add expires_at column to optimization_runs

Revision ID: 004_opt_run_expires_at
Revises: 003_volunteer_delivery
Create Date: 2026-12-20 16:08:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '004_opt_run_expires_at'
down_revision: str | None = '003_volunteer_delivery'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        'optimization_runs',
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('optimization_runs', 'expires_at')
