"""Base Rudra tables - Organizations, Users, Inventory, Requests, Items, Donations

Revision ID: 000_base_rudra_tables
Revises: 
Create Date: 2024-12-18 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '000_base_rudra_tables'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ═══════════════════════════════════════════════════════════════════════
    # Enums
    # ═══════════════════════════════════════════════════════════════════════

    org_status_enum = sa.Enum(
        'active', 'inactive', 'suspended', 'archived',
        name='organization_status', native_enum=False
    )
    org_status_enum.create(op.get_bind(), checkfirst=True)

    user_status_enum = sa.Enum(
        'active', 'inactive', 'suspended', 'pending_verification', 'deleted',
        name='user_status', native_enum=False
    )
    user_status_enum.create(op.get_bind(), checkfirst=True)

    membership_role_enum = sa.Enum(
        'owner', 'admin', 'manager', 'volunteer', 'viewer',
        name='membership_role', native_enum=False
    )
    membership_role_enum.create(op.get_bind(), checkfirst=True)

    item_category_enum = sa.Enum(
        'blankets', 'food', 'water', 'medical', 'clothing',
        'hygiene', 'shelter', 'tools', 'other',
        name='item_category', native_enum=False
    )
    item_category_enum.create(op.get_bind(), checkfirst=True)

    unit_of_measure_enum = sa.Enum(
        'each', 'case', 'pallet', 'kg', 'g', 'l', 'ml', 'm', 'm2',
        name='unit_of_measure', native_enum=False
    )
    unit_of_measure_enum.create(op.get_bind(), checkfirst=True)

    inventory_batch_status_enum = sa.Enum(
        'available', 'reserved', 'in_transit', 'delivered',
        'expired', 'damaged', 'quarantined', 'recalled',
        name='inventory_batch_status', native_enum=False
    )
    inventory_batch_status_enum.create(op.get_bind(), checkfirst=True)

    movement_type_enum = sa.Enum(
        'received', 'reserved', 'reservation_released', 'pickup',
        'delivery', 'partial_delivery', 'return', 'adjustment',
        'expired', 'damaged', 'recalled',
        name='movement_type', native_enum=False
    )
    movement_type_enum.create(op.get_bind(), checkfirst=True)

    request_status_enum = sa.Enum(
        'draft', 'submitted', 'matching', 'proposal_ready', 'approved',
        'partially_fulfilled', 'fulfilled', 'cancelled', 'expired',
        name='request_status', native_enum=False
    )
    request_status_enum.create(op.get_bind(), checkfirst=True)

    request_priority_enum = sa.Enum(
        'low', 'normal', 'high', 'urgent', 'emergency',
        name='request_priority', native_enum=False
    )
    request_priority_enum.create(op.get_bind(), checkfirst=True)

    donation_status_enum = sa.Enum(
        'pending', 'scheduled', 'in_transit', 'received', 'verified',
        'cancelled', 'rejected',
        name='donation_status', native_enum=False
    )
    donation_status_enum.create(op.get_bind(), checkfirst=True)

    donation_priority_enum = sa.Enum(
        'low', 'normal', 'high', 'urgent',
        name='donation_priority', native_enum=False
    )
    donation_priority_enum.create(op.get_bind(), checkfirst=True)

    file_type_enum = sa.Enum(
        'image', 'document', 'spreadsheet', 'other',
        name='file_type', native_enum=False
    )
    file_type_enum.create(op.get_bind(), checkfirst=True)

    storage_status_enum = sa.Enum(
        'uploading', 'processing', 'ready', 'failed', 'deleted',
        name='storage_status', native_enum=False
    )
    storage_status_enum.create(op.get_bind(), checkfirst=True)

    # ═══════════════════════════════════════════════════════════════════════
    # Auth & Organization Tables
    # ═══════════════════════════════════════════════════════════════════════

    op.create_table(
        'organizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('slug', sa.String(100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('logo_url', sa.String(500), nullable=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('phone', sa.String(32), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('city', sa.String(100), nullable=True),
        sa.Column('state', sa.String(100), nullable=True),
        sa.Column('postal_code', sa.String(20), nullable=True),
        sa.Column('country', sa.String(100), nullable=True),
        sa.Column('status', org_status_enum, nullable=False, server_default='active'),
        sa.Column('settings', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('cognito_user_pool_id', sa.String(100), nullable=True),
        sa.Column('cognito_client_id', sa.String(100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug', name='uq_organizations_slug'),
    )
    op.create_index('ix_organizations_status', 'organizations', ['status'])
    op.create_index('ix_organizations_slug', 'organizations', ['slug'])

    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('cognito_sub', sa.String(100), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('phone', sa.String(32), nullable=True),
        sa.Column('full_name', sa.String(255), nullable=False),
        sa.Column('avatar_url', sa.String(500), nullable=True),
        sa.Column('status', user_status_enum, nullable=False, server_default='pending_verification'),
        sa.Column('preferred_language', sa.String(10), nullable=True),
        sa.Column('timezone', sa.String(50), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('cognito_sub', name='uq_users_cognito_sub'),
        sa.UniqueConstraint('email', name='uq_users_email'),
    )
    op.create_index('ix_users_email', 'users', ['email'])
    op.create_index('ix_users_cognito_sub', 'users', ['cognito_sub'])
    op.create_index('ix_users_status', 'users', ['status'])

    op.create_table(
        'memberships',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('role', sa.Enum('owner', 'admin', 'manager', 'volunteer', 'viewer', name='membership_role', native_enum=False), nullable=False, server_default='viewer'),
        sa.Column('permissions', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('joined_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('left_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('invited_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('invited_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['invited_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'organization_id', name='uq_memberships_user_org'),
    )
    op.create_index('ix_memberships_user_active', 'memberships', ['user_id', 'is_active'])
    op.create_index('ix_memberships_org_active', 'memberships', ['organization_id', 'is_active'])
    op.create_index('ix_memberships_user_org_role', 'memberships', ['user_id', 'organization_id', 'role'])

    # ════════════════════════════════════════════════════════════════════════
    # Common Domain Tables (Items, Categories, Units)
    # ═══════════════════════════════════════════════════════════════════════

    op.create_table(
        'items',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('sku', sa.String(64), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.Enum('blankets', 'food', 'water', 'medical', 'clothing', 'hygiene', 'shelter', 'tools', 'other', name='item_category', native_enum=False), nullable=False),
        sa.Column('unit_of_measure', sa.Enum('each', 'case', 'pallet', 'kg', 'g', 'l', 'ml', 'm', 'm2', name='unit_of_measure', native_enum=False), nullable=False),
        sa.Column('units_per_case', sa.Integer(), nullable=True),
        sa.Column('weight_per_unit_kg', sa.Float(), nullable=True),
        sa.Column('volume_per_unit_m3', sa.Float(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_perishable', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('shelf_life_days', sa.Integer(), nullable=True),
        sa.Column('specifications', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organization_id', 'sku', name='uq_items_org_sku'),
    )
    op.create_index('ix_items_org_category', 'items', ['organization_id', 'category'])
    op.create_index('ix_items_org_active', 'items', ['organization_id', 'is_active'])
    op.create_index('ix_items_org_sku', 'items', ['organization_id', 'sku'])

    # ════════════════════════════════════════════════════════════════════════
    # Inventory Tables
    # ═══════════════════════════════════════════════════════════════════════

    op.create_table(
        'inventory_batches',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('sku', sa.String(64), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('category', sa.Enum('blankets', 'food', 'water', 'medical', 'clothing', 'hygiene', 'shelter', 'tools', 'other', name='item_category', native_enum=False), nullable=False),
        sa.Column('unit_of_measure', sa.Enum('each', 'case', 'pallet', 'kg', 'g', 'l', 'ml', 'm', 'm2', name='unit_of_measure', native_enum=False), nullable=False),
        sa.Column('quantity_total', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_available', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_reserved', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_in_transit', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_delivered', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('status', sa.Enum('available', 'reserved', 'in_transit', 'delivered', 'expired', 'damaged', 'quarantined', 'recalled', name='inventory_batch_status', native_enum=False), nullable=False, server_default='available'),
        sa.Column('location', sa.String(255), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('expiration_date', sa.Date(), nullable=True),
        sa.Column('received_date', sa.Date(), nullable=False),
        sa.Column('condition_notes', sa.Text(), nullable=True),
        sa.Column('is_damaged', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['item_id'], ['items.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_inventory_batches_org_status', 'inventory_batches', ['organization_id', 'status'])
    op.create_index('ix_inventory_batches_org_sku', 'inventory_batches', ['organization_id', 'sku'])
    op.create_index('ix_inventory_batches_item', 'inventory_batches', ['item_id'])
    op.create_index('ix_inventory_batches_expiration', 'inventory_batches', ['expiration_date'])
    op.create_check_constraint(
        'ck_inventory_batches_invariant',
        'inventory_batches',
        'quantity_total = quantity_available + quantity_reserved + quantity_in_transit'
    )
    op.create_check_constraint(
        'ck_inventory_batches_nonnegative',
        'inventory_batches',
        'quantity_available >= 0 AND quantity_reserved >= 0 AND quantity_in_transit >= 0 AND quantity_delivered >= 0'
    )

    op.create_table(
        'inventory_movements',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('batch_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('type', sa.Enum('received', 'reserved', 'reservation_released', 'pickup', 'delivery', 'partial_delivery', 'return', 'adjustment', 'expired', 'damaged', 'recalled', name='movement_type', native_enum=False), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('quantity_before', sa.Integer(), nullable=False),
        sa.Column('quantity_after', sa.Integer(), nullable=False),
        sa.Column('reference_type', sa.String(64), nullable=True),
        sa.Column('reference_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['batch_id'], ['inventory_batches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_inventory_movements_batch_created', 'inventory_movements', ['batch_id', 'created_at'])
    op.create_index('ix_inventory_movements_org_created', 'inventory_movements', ['organization_id', 'created_at'])
    op.create_index('ix_inventory_movements_reference', 'inventory_movements', ['reference_type', 'reference_id'])
    op.create_index('ix_inventory_movements_type', 'inventory_movements', ['type'])

    # ════════════════════════════════════════════════════════════════════════
    # Request Tables
    # ═══════════════════════════════════════════════════════════════════════

    op.create_table(
        'requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_number', sa.String(64), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.Enum('draft', 'submitted', 'matching', 'proposal_ready', 'approved', 'partially_fulfilled', 'fulfilled', 'cancelled', 'expired', name='request_status', native_enum=False), nullable=False, server_default='draft'),
        sa.Column('priority', sa.Enum('low', 'normal', 'high', 'urgent', 'emergency', name='request_priority', native_enum=False), nullable=False, server_default='normal'),
        sa.Column('needed_by', sa.Date(), nullable=True),
        sa.Column('delivery_address', sa.Text(), nullable=True),
        sa.Column('delivery_instructions', sa.Text(), nullable=True),
        sa.Column('contact_name', sa.String(255), nullable=True),
        sa.Column('contact_phone', sa.String(32), nullable=True),
        sa.Column('contact_email', sa.String(255), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('approved_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('request_number', name='uq_requests_number'),
    )
    op.create_index('ix_requests_org_status', 'requests', ['organization_id', 'status'])
    op.create_index('ix_requests_org_created', 'requests', ['organization_id', 'created_at'])
    op.create_index('ix_requests_needed_by', 'requests', ['needed_by'])

    op.create_table(
        'request_items',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('sku', sa.String(64), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.Enum('blankets', 'food', 'water', 'medical', 'clothing', 'hygiene', 'shelter', 'tools', 'other', name='item_category', native_enum=False), nullable=False),
        sa.Column('unit_of_measure', sa.Enum('each', 'case', 'pallet', 'kg', 'g', 'l', 'ml', 'm', 'm2', name='unit_of_measure', native_enum=False), nullable=False),
        sa.Column('quantity_requested', sa.Integer(), nullable=False),
        sa.Column('quantity_fulfilled', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_allocated', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('specifications', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('is_fulfilled', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['request_id'], ['requests.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['item_id'], ['items.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_request_items_request', 'request_items', ['request_id'])
    op.create_index('ix_request_items_sku', 'request_items', ['sku'])
    op.create_index('ix_request_items_item', 'request_items', ['item_id'])

    # ════════════════════════════════════════════════════════════════════════
    # Donation Tables
    # ═══════════════════════════════════════════════════════════════════════

    op.create_table(
        'donations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('donation_number', sa.String(64), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.Enum('pending', 'scheduled', 'in_transit', 'received', 'verified', 'cancelled', 'rejected', name='donation_status', native_enum=False), nullable=False, server_default='pending'),
        sa.Column('priority', sa.Enum('low', 'normal', 'high', 'urgent', name='donation_priority', native_enum=False), nullable=False, server_default='normal'),
        sa.Column('donor_name', sa.String(255), nullable=True),
        sa.Column('donor_email', sa.String(255), nullable=True),
        sa.Column('donor_phone', sa.String(32), nullable=True),
        sa.Column('donor_organization', sa.String(255), nullable=True),
        sa.Column('scheduled_pickup_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('actual_pickup_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('received_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('pickup_address', sa.Text(), nullable=True),
        sa.Column('pickup_contact_name', sa.String(255), nullable=True),
        sa.Column('pickup_contact_phone', sa.String(32), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('received_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('verified_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['received_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['verified_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('donation_number', name='uq_donations_number'),
    )
    op.create_index('ix_donations_org_status', 'donations', ['organization_id', 'status'])
    op.create_index('ix_donations_org_created', 'donations', ['organization_id', 'created_at'])
    op.create_index('ix_donations_status', 'donations', ['status'])

    op.create_table(
        'donation_items',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('donation_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('sku', sa.String(64), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.Enum('blankets', 'food', 'water', 'medical', 'clothing', 'hygiene', 'shelter', 'tools', 'other', name='item_category', native_enum=False), nullable=False),
        sa.Column('unit_of_measure', sa.Enum('each', 'case', 'pallet', 'kg', 'g', 'l', 'ml', 'm', 'm2', name='unit_of_measure', native_enum=False), nullable=False),
        sa.Column('quantity_pledged', sa.Integer(), nullable=False),
        sa.Column('quantity_received', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quantity_verified', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('condition_notes', sa.Text(), nullable=True),
        sa.Column('is_damaged', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('is_expired', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('specifications', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['donation_id'], ['donations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['item_id'], ['items.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_donation_items_donation', 'donation_items', ['donation_id'])
    op.create_index('ix_donation_items_sku', 'donation_items', ['sku'])
    op.create_index('ix_donation_items_category', 'donation_items', ['category'])

    # ════════════════════════════════════════════════════════════════════════
    # Storage Tables
    # ═══════════════════════════════════════════════════════════════════════

    op.create_table(
        'stored_files',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('original_filename', sa.String(255), nullable=False),
        sa.Column('content_type', sa.String(100), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('file_type', sa.Enum('image', 'document', 'spreadsheet', 'other', name='file_type', native_enum=False), nullable=False),
        sa.Column('storage_key', sa.String(500), nullable=False),
        sa.Column('bucket_name', sa.String(255), nullable=True),
        sa.Column('region', sa.String(100), nullable=True),
        sa.Column('status', sa.Enum('uploading', 'processing', 'ready', 'failed', 'deleted', name='storage_status', native_enum=False), nullable=False, server_default='uploading'),
        sa.Column('checksum', sa.String(64), nullable=True),
        sa.Column('width', sa.Integer(), nullable=True),
        sa.Column('height', sa.Integer(), nullable=True),
        sa.Column('page_count', sa.Integer(), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('uploaded_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('storage_key', name='uq_stored_files_key'),
    )
    op.create_index('ix_stored_files_org_status', 'stored_files', ['organization_id', 'status'])
    op.create_index('ix_stored_files_uploaded_by', 'stored_files', ['uploaded_by'])
    op.create_index('ix_stored_files_checksum', 'stored_files', ['checksum'])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('stored_files')
    op.drop_table('donation_items')
    op.drop_table('donations')
    op.drop_table('request_items')
    op.drop_table('requests')
    op.drop_table('inventory_movements')
    op.drop_table('inventory_batches')
    op.drop_table('items')
    op.drop_table('memberships')
    op.drop_table('users')
    op.drop_table('organizations')

    # Drop enums
    op.execute("DROP TYPE IF EXISTS storage_status")
    op.execute("DROP TYPE IF EXISTS file_type")
    op.execute("DROP TYPE IF EXISTS donation_priority")
    op.execute("DROP TYPE IF EXISTS donation_status")
    op.execute("DROP TYPE IF EXISTS request_priority")
    op.execute("DROP TYPE IF EXISTS request_status")
    op.execute("DROP TYPE IF EXISTS movement_type")
    op.execute("DROP TYPE IF EXISTS inventory_batch_status")
    op.execute("DROP TYPE IF EXISTS unit_of_measure")
    op.execute("DROP TYPE IF EXISTS item_category")
    op.execute("DROP TYPE IF EXISTS membership_role")
    op.execute("DROP TYPE IF EXISTS user_status")
    op.execute("DROP TYPE IF EXISTS organization_status")