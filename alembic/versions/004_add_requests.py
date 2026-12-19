"""add_requests

Revision ID: 004
Revises: 003
Create Date: 2024-12-18 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '004'
down_revision: Union[str, None] = '003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create shelter_requests table
    op.create_table(
        'shelter_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text('gen_random_uuid()')),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('requester_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('delivery_location_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('locations.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, default='DRAFT'),
        sa.Column('urgency', sa.String(50), nullable=False, default='MEDIUM'),
        sa.Column('required_by', sa.DateTime(timezone=True), nullable=True),
        sa.Column('notes', sa.String(2000), nullable=True),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fulfilled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index('ix_shelter_requests_org_status', 'shelter_requests', ['organization_id', 'status'])
    op.create_index('ix_shelter_requests_required_by', 'shelter_requests', ['required_by'])
    op.create_index('ix_shelter_requests_urgency', 'shelter_requests', ['urgency'])

    # Create request_items table
    op.create_table(
        'request_items',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text('gen_random_uuid()')),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('shelter_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('items.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('unit_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('units.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('requested_quantity', sa.Integer(), nullable=False),
        sa.Column('allocated_quantity', sa.Integer(), default=0, nullable=False),
        sa.Column('fulfilled_quantity', sa.Integer(), default=0, nullable=False),
        sa.Column('notes', sa.String(1000), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index('ix_request_items_request', 'request_items', ['request_id'])
    op.create_index('ix_request_items_item', 'request_items', ['item_id'])
    op.create_check_constraint('ck_requested_qty_positive', 'request_items', 'requested_quantity > 0')
    op.create_check_constraint('ck_allocated_qty_nonneg', 'request_items', 'allocated_quantity >= 0')
    op.create_check_constraint('ck_fulfilled_qty_nonneg', 'request_items', 'fulfilled_quantity >= 0')
    op.create_check_constraint('ck_allocated_le_requested', 'request_items', 'allocated_quantity <= requested_quantity')
    op.create_check_constraint('ck_fulfilled_le_allocated', 'request_items', 'fulfilled_quantity <= allocated_quantity')


def downgrade() -> None:
    op.drop_table('request_items')
    op.drop_table('shelter_requests')