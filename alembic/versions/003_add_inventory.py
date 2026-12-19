"""add_inventory

Revision ID: 003
Revises: 002
Create Date: 2024-12-18 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '003'
down_revision: Union[str, None] = '002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create inventory_batches table
    op.create_table(
        'inventory_batches',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text('gen_random_uuid()')),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('location_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('locations.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('items.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('unit_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('units.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('condition', sa.String(50), nullable=False, default='NEW'),
        sa.Column('state', sa.String(50), nullable=False, default='AVAILABLE'),
        sa.Column('expiry_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('provenance', sa.String(500), nullable=True),
        sa.Column('on_hand', sa.Integer(), default=0, nullable=False),
        sa.Column('reserved', sa.Integer(), default=0, nullable=False),
        sa.Column('in_transit', sa.Integer(), default=0, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index('ix_inventory_batches_org_item_loc', 'inventory_batches', ['organization_id', 'item_id', 'location_id'])
    op.create_index('ix_inventory_batches_expiry', 'inventory_batches', ['expiry_date'])
    op.create_index('ix_inventory_batches_state', 'inventory_batches', ['state'])
    op.create_check_constraint('ck_on_hand_nonneg', 'inventory_batches', 'on_hand >= 0')
    op.create_check_constraint('ck_reserved_nonneg', 'inventory_batches', 'reserved >= 0')
    op.create_check_constraint('ck_in_transit_nonneg', 'inventory_batches', 'in_transit >= 0')

    # Create inventory_movements table
    op.create_table(
        'inventory_movements',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text('gen_random_uuid()')),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('batch_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('inventory_batches.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('reason', sa.String(50), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('reference_type', sa.String(50), nullable=True),
        sa.Column('reference_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('from_location_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('locations.id', ondelete='SET NULL'), nullable=True),
        sa.Column('to_location_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('locations.id', ondelete='SET NULL'), nullable=True),
        sa.Column('notes', sa.String(1000), nullable=True),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_inventory_movements_batch', 'inventory_movements', ['batch_id'])
    op.create_index('ix_inventory_movements_org_created', 'inventory_movements', ['organization_id', 'created_at'])
    op.create_index('ix_inventory_movements_reference', 'inventory_movements', ['reference_type', 'reference_id'])


def downgrade() -> None:
    op.drop_table('inventory_movements')
    op.drop_table('inventory_batches')