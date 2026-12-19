"""Add volunteer and delivery tables

Revision ID: 003_volunteer_delivery
Revises: 002_add_allocation_tables
Create Date: 2024-12-19 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '003_volunteer_delivery'
down_revision: str = '002_add_allocation_tables'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Volunteer status enum
    volunteer_status_enum = sa.Enum(
        'pending', 'active', 'inactive', 'suspended', 'deactivated',
        name='volunteer_status',
        native_enum=False,
    )
    volunteer_status_enum.create(op.get_bind(), checkfirst=True)

    # Delivery status enum
    delivery_status_enum = sa.Enum(
        'created', 'assigned', 'accepted', 'pickup_ready', 'picked_up',
        'in_transit', 'partially_delivered', 'delivered',
        'assignment_rejected', 'reassignment_required', 'failed',
        'cancelled', 'discrepancy_reported', 'return_initiated', 'returned',
        name='delivery_status',
        native_enum=False,
    )
    delivery_status_enum.create(op.get_bind(), checkfirst=True)

    # Create volunteers table
    op.create_table(
        'volunteers',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('full_name', sa.String(255), nullable=False),
        sa.Column('phone', sa.String(32), nullable=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('status', volunteer_status_enum, nullable=False, server_default='pending'),
        sa.Column('is_available', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('availability_notes', sa.Text(), nullable=True),
        sa.Column('service_area', sa.String(255), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('max_distance_km', sa.Float(), nullable=True),
        sa.Column('skills', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('certifications', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('languages', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('availability_windows', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('has_vehicle', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('vehicle_type', sa.String(64), nullable=True),
        sa.Column('vehicle_capacity_kg', sa.Float(), nullable=True),
        sa.Column('emergency_contact_name', sa.String(255), nullable=True),
        sa.Column('emergency_contact_phone', sa.String(32), nullable=True),
        sa.Column('activated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('activated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('deactivated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deactivated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('deactivation_reason', sa.Text(), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['activated_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['deactivated_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_volunteers_user_id'),
    )
    op.create_index('ix_volunteers_org_status', 'volunteers', ['organization_id', 'status'])
    op.create_index('ix_volunteers_user', 'volunteers', ['user_id'])
    op.create_index('ix_volunteers_service_area', 'volunteers', ['service_area'])

    # Create volunteer_status_history table
    op.create_table(
        'volunteer_status_history',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('volunteer_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('from_status', volunteer_status_enum, nullable=True),
        sa.Column('to_status', volunteer_status_enum, nullable=False),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['volunteer_id'], ['volunteers.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_volunteer_status_history_volunteer', 'volunteer_status_history', ['volunteer_id'])
    op.create_index('ix_volunteer_status_history_created', 'volunteer_status_history', ['created_at'])

    # Create delivery_tasks table
    op.create_table(
        'delivery_tasks',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('allocation_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_item_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('assigned_volunteer_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('unit_of_measure', sa.String(32), nullable=False),
        sa.Column('pickup_location', sa.String(500), nullable=True),
        sa.Column('pickup_latitude', sa.Float(), nullable=True),
        sa.Column('pickup_longitude', sa.Float(), nullable=True),
        sa.Column('pickup_instructions', sa.Text(), nullable=True),
        sa.Column('pickup_contact_name', sa.String(255), nullable=True),
        sa.Column('pickup_contact_phone', sa.String(32), nullable=True),
        sa.Column('delivery_address', sa.String(500), nullable=False),
        sa.Column('delivery_latitude', sa.Float(), nullable=True),
        sa.Column('delivery_longitude', sa.Float(), nullable=True),
        sa.Column('delivery_instructions', sa.Text(), nullable=True),
        sa.Column('delivery_contact_name', sa.String(255), nullable=True),
        sa.Column('delivery_contact_phone', sa.String(32), nullable=True),
        sa.Column('status', delivery_status_enum, nullable=False, server_default='created'),
        sa.Column('quantity_picked_up', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_delivered', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_returned', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_failed', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('assigned_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('pickup_ready_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('picked_up_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('in_transit_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('delivered_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('failed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('returned_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('failure_reason', sa.Text(), nullable=True),
        sa.Column('discrepancy_reason', sa.Text(), nullable=True),
        sa.Column('discrepancy_quantity', sa.Integer(), nullable=True),
        sa.Column('return_reason', sa.Text(), nullable=True),
        sa.Column('return_confirmed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('return_confirmed_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('assigned_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('last_updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['allocation_id'], ['allocations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['request_id'], ['requests.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['request_item_id'], ['request_items.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['assigned_volunteer_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['assigned_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['last_updated_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['return_confirmed_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('allocation_id', name='uq_delivery_tasks_allocation_id'),
    )
    op.create_index('ix_delivery_tasks_org_status', 'delivery_tasks', ['organization_id', 'status'])
    op.create_index('ix_delivery_tasks_volunteer', 'delivery_tasks', ['assigned_volunteer_id'])
    op.create_index('ix_delivery_tasks_allocation', 'delivery_tasks', ['allocation_id'])
    op.create_index('ix_delivery_tasks_status_created', 'delivery_tasks', ['status', 'created_at'])

    # Create delivery_status_history table
    op.create_table(
        'delivery_status_history',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('delivery_task_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('from_status', delivery_status_enum, nullable=True),
        sa.Column('to_status', delivery_status_enum, nullable=False),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['delivery_task_id'], ['delivery_tasks.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_delivery_status_history_task', 'delivery_status_history', ['delivery_task_id'])
    op.create_index('ix_delivery_status_history_created', 'delivery_status_history', ['created_at'])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('delivery_status_history')
    op.drop_table('delivery_tasks')
    op.drop_table('volunteer_status_history')
    op.drop_table('volunteers')

    # Drop enums
    sa.Enum(name='delivery_status', native_enum=False).drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='volunteer_status', native_enum=False).drop(op.get_bind(), checkfirst=True)