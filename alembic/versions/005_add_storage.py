"""add_storage

Revision ID: 005
Revises: 004
Create Date: 2024-12-18 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '005'
down_revision: Union[str, None] = '004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create stored_files table
    op.create_table(
        'stored_files',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text('gen_random_uuid()')),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('uploaded_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('object_key', sa.String(500), nullable=False),
        sa.Column('bucket', sa.String(100), nullable=False, default='local'),
        sa.Column('original_filename', sa.String(255), nullable=False),
        sa.Column('content_type', sa.String(100), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('etag', sa.String(100), nullable=True),
        sa.Column('metadata', sa.String(2000), nullable=True),
        sa.Column('purpose', sa.String(50), nullable=True),
        sa.Column('related_type', sa.String(50), nullable=True),
        sa.Column('related_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_stored_files_object_key', 'stored_files', ['object_key'])
    op.create_index('ix_stored_files_org_purpose', 'stored_files', ['organization_id', 'purpose'])
    op.create_index('ix_stored_files_related', 'stored_files', ['related_type', 'related_id'])


def downgrade() -> None:
    op.drop_table('stored_files')