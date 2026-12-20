"""Storage models - File uploads and document storage."""

from __future__ import annotations

from datetime import datetime
from enum import Enum as PyEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.base import Base


class FileType(PyEnum):
    """File type categories."""

    IMAGE = "image"
    DOCUMENT = "document"
    SPREADSHEET = "spreadsheet"
    OTHER = "other"


class StorageStatus(PyEnum):
    """File storage status."""

    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"
    DELETED = "deleted"


class StoredFile(Base):
    """Stored file metadata."""

    __tablename__ = "stored_files"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Original file info
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    file_type: Mapped[FileType] = mapped_column(
        Enum(FileType, native_enum=False),
        nullable=False,
        index=True,
    )

    # Storage location
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False, unique=True, index=True)
    bucket_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Processing
    status: Mapped[StorageStatus] = mapped_column(
        Enum(StorageStatus, native_enum=False),
        nullable=False,
        default=StorageStatus.UPLOADING,
        index=True,
    )
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)  # SHA256
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)  # For images
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)  # For images
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)  # For documents

    # Metadata
    meta: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    # Actor tracking
    uploaded_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False,
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_stored_files_org_status", "organization_id", "status"),
        Index("ix_stored_files_uploaded_by", "uploaded_by"),
        Index("ix_stored_files_checksum", "checksum"),
    )