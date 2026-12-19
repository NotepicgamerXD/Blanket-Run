"""Add allocation tables

Revision ID: 002_add_allocation_tables
Revises: 95dc4c50b245
Create Date: 2024-12-19 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '002_add_allocation_tables'
down_revision: str = '95dc4c50b245'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Allocation status enum
    allocation_status_enum = sa.Enum(
        'proposed', 'approved', 'reserved', 'rejected', 'cancelled',
        'stale', 'expired', 'reservation_failed', 'partially_fulfilled', 'fulfilled',
        name='allocation_status',
        native_enum=False,
    )
    allocation_status_enum.create(op.get_bind(), checkfirst=True)

    # Create allocations table
    op.create_table(
        'allocations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('proposal_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('batch_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_item_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('unit_of_measure', sa.String(32), nullable=False),
        sa.Column('status', allocation_status_enum, nullable=False, server_default='proposed'),
        sa.Column('approved_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
        sa.Column('reserved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('reservation_failure_reason', sa.Text(), nullable=True),
        sa.Column('quantity_fulfilled', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('fulfilled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('cancellation_reason', sa.Text(), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('stale_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['proposal_id'], ['proposed_allocations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['batch_id'], ['inventory_batches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['request_id'], ['requests.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['request_item_id'], ['request_items.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['cancelled_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('proposal_id', name='uq_allocations_proposal_id'),
    )
    op.create_index('ix_allocations_org_status', 'allocations', ['organization_id', 'status'])
    op.create_index('ix_allocations_batch', 'allocations', ['batch_id'])
    op.create_index('ix_allocations_request', 'allocations', ['request_id'])
    op.create_index('ix_allocations_status_expires', 'allocations', ['status', 'expires_at'])
    op.create_index('ix_allocations_status_stale', 'allocations', ['status', 'stale_at'])

    # Create allocation_status_history table
    op.create_table(
        'allocation_status_history',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('allocation_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('proposal_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('from_status', allocation_status_enum, nullable=True),
        sa.Column('to_status', allocation_status_enum, nullable=False),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['allocation_id'], ['allocations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['proposal_id'], ['proposed_allocations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_allocation_status_history_allocation', 'allocation_status_history', ['allocation_id'])
    op.create_index('ix_allocation_status_history_created', 'allocation_status_history', ['created_at'])

    # Add check constraint for fulfillment not exceeding quantity
    op.create_check_constraint(
        'ck_allocations_fulfillment',
        'allocations',
        'quantity_fulfilled <= quantity',
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('allocation_status_history')
    op.drop_table('allocations')

    # Drop enums
    sa.Enum(name='allocation_status', native_enum=False).drop(op.get_bind(), checkfirst=True)