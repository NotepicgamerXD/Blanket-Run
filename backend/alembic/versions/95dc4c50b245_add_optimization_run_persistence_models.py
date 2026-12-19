"""Add optimization run persistence models

Revision ID: 95dc4c50b245
Revises:
Create Date: 2024-12-18 15:52:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '95dc4c50b245'
down_revision: str = '000_base_rudra_tables'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Create optimization_runs table
    op.create_table(
        'optimization_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('triggered_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            'status',
            sa.Enum(
                'pending', 'running', 'completed', 'infeasible', 'timeout',
                'model_invalid', 'failed',
                name='optimization_run_status',
                native_enum=False
            ),
            nullable=False,
            server_default='pending'
        ),
        sa.Column('solver_status', sa.String(50), nullable=True),
        sa.Column('objective_value', sa.Float(), nullable=True),
        sa.Column('objective_weights', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('policy_version', sa.String(50), nullable=True),
        sa.Column('solver_config', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('snapshot_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('solver_time_seconds', sa.Float(), nullable=True),
        sa.Column('total_time_seconds', sa.Float(), nullable=True),
        sa.Column('input_summary', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('error_details', postgresql.JSONB(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now()
        ),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_optimization_runs_org_status', 'optimization_runs', ['organization_id', 'status'])
    op.create_index('ix_optimization_runs_org_created', 'optimization_runs', ['organization_id', 'created_at'])
    op.create_index('ix_optimization_runs_triggered_by', 'optimization_runs', ['triggered_by'])
    op.create_index('ix_optimization_runs_snapshot_id', 'optimization_runs', ['snapshot_id'])

    # Create optimization_snapshots table
    op.create_table(
        'optimization_snapshots',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('schema_version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column(
            'snapshot_at',
            sa.DateTime(timezone=True),
            nullable=False
        ),
        sa.Column('inventory_batches', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('resource_requests', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('policy_config', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('input_hash', sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['run_id'], ['optimization_runs.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('run_id', name='uq_optimization_snapshots_run_id')
    )
    op.create_index('ix_optimization_snapshots_run', 'optimization_snapshots', ['run_id'])

    # Create proposed_allocations table
    op.create_table(
        'proposed_allocations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('batch_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_item_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('unit_of_measure', sa.String(32), nullable=False),
        sa.Column('priority_weight', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('fill_rate', sa.Float(), nullable=False),
        sa.Column(
            'status',
            sa.Enum(
                'proposed', 'approved', 'rejected', 'expired', 'superseded',
                name='proposed_allocation_status',
                native_enum=False
            ),
            nullable=False,
            server_default='proposed'
        ),
        sa.Column('explanation', sa.Text(), nullable=True),
        sa.Column('eligibility_evidence', postgresql.JSONB(), nullable=True),
        sa.Column('objective_contribution', postgresql.JSONB(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now()
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['run_id'], ['optimization_runs.id'], ondelete='CASCADE')
    )
    op.create_index('ix_proposed_allocations_run_status', 'proposed_allocations', ['run_id', 'status'])
    op.create_index('ix_proposed_allocations_batch', 'proposed_allocations', ['batch_id'])
    op.create_index('ix_proposed_allocations_request', 'proposed_allocations', ['request_id'])
    op.create_index('ix_proposed_allocations_request_item', 'proposed_allocations', ['request_item_id'])


def downgrade() -> None:
    op.drop_index('ix_proposed_allocations_request_item', table_name='proposed_allocations')
    op.drop_index('ix_proposed_allocations_request', table_name='proposed_allocations')
    op.drop_index('ix_proposed_allocations_batch', table_name='proposed_allocations')
    op.drop_index('ix_proposed_allocations_run_status', table_name='proposed_allocations')
    op.drop_table('proposed_allocations')

    op.drop_index('ix_optimization_snapshots_run', table_name='optimization_snapshots')
    op.drop_table('optimization_snapshots')

    op.drop_index('ix_optimization_runs_snapshot_id', table_name='optimization_runs')
    op.drop_index('ix_optimization_runs_triggered_by', table_name='optimization_runs')
    op.drop_index('ix_optimization_runs_org_created', table_name='optimization_runs')
    op.drop_index('ix_optimization_runs_org_status', table_name='optimization_runs')
    op.drop_table('optimization_runs')

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS optimization_run_status")
    op.execute("DROP TYPE IF EXISTS proposed_allocation_status")
