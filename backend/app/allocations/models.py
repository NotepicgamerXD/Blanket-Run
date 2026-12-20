"""Allocation models and state machine.

This module defines the allocation lifecycle state machine and persistence models.
Rudra owns the shared inventory/request models; this module only references them via FK.
"""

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
from app.optimization.persistence.models import ProposedAllocation


class AllocationStatus(PyEnum):
    """Allocation lifecycle statuses."""

    PROPOSED = "proposed"
    APPROVED = "approved"
    RESERVED = "reserved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    STALE = "stale"
    EXPIRED = "expired"
    RESERVATION_FAILED = "reservation_failed"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"


# Legal state transitions: from_status -> set of valid next statuses
ALLOCATION_TRANSITIONS: dict[AllocationStatus, set[AllocationStatus]] = {
    AllocationStatus.PROPOSED: {
        AllocationStatus.APPROVED,
        AllocationStatus.REJECTED,
        AllocationStatus.CANCELLED,
        AllocationStatus.STALE,
        AllocationStatus.EXPIRED,
    },
    AllocationStatus.APPROVED: {
        AllocationStatus.RESERVED,
        AllocationStatus.RESERVATION_FAILED,
        AllocationStatus.CANCELLED,
        AllocationStatus.EXPIRED,
    },
    AllocationStatus.RESERVED: {
        AllocationStatus.PARTIALLY_FULFILLED,
        AllocationStatus.FULFILLED,
        AllocationStatus.CANCELLED,
        AllocationStatus.EXPIRED,
    },
    AllocationStatus.PARTIALLY_FULFILLED: {
        AllocationStatus.FULFILLED,
        AllocationStatus.CANCELLED,
        AllocationStatus.EXPIRED,
    },
    AllocationStatus.FULFILLED: {},
    AllocationStatus.REJECTED: {},
    AllocationStatus.CANCELLED: {},
    AllocationStatus.STALE: {},
    AllocationStatus.EXPIRED: {},
    AllocationStatus.RESERVATION_FAILED: {
        AllocationStatus.CANCELLED,
    },
}


def is_valid_transition(from_status: AllocationStatus, to_status: AllocationStatus) -> bool:
    """Check if a state transition is valid."""
    return to_status in ALLOCATION_TRANSITIONS.get(from_status, set())


class Allocation(Base):
    """Allocation record tracking the full lifecycle from proposal to fulfillment."""

    __tablename__ = "allocations"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    # Reference to the original proposal
    proposal_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("proposed_allocations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # Organization scoping (FK to Rudra's organizations table)
    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Shared domain entity references (FKs to Rudra's tables)
    batch_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("inventory_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    request_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    request_item_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("request_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Allocation details
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_of_measure: Mapped[str] = mapped_column(String(32), nullable=False)

    # Allocation status
    status: Mapped[AllocationStatus] = mapped_column(
        Enum(AllocationStatus, native_enum=False),
        nullable=False,
        default=AllocationStatus.PROPOSED,
        index=True,
    )

    # Approval tracking
    approved_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Reservation tracking
    reserved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reservation_failure_reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    # Fulfillment tracking
    quantity_fulfilled: Mapped[int] = mapped_column(Integer, default=0)
    fulfilled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Cancellation tracking
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Expiration
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    stale_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    # Metadata (renamed from 'metadata' to avoid SQLAlchemy reserved name)
    meta: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationships
    proposal: Mapped[ProposedAllocation] = relationship(
        lambda: ProposedAllocation,
        backref="allocation"
    )
    status_history: Mapped[list[AllocationStatusHistory]] = relationship(
        back_populates="allocation",
        cascade="all, delete-orphan",
        order_by="AllocationStatusHistory.created_at",
    )

    __table_args__ = (
        Index("ix_allocations_org_status", "organization_id", "status"),
        Index("ix_allocations_batch", "batch_id"),
        Index("ix_allocations_request", "request_id"),
        Index("ix_allocations_status_expires", "status", "expires_at"),
    )


class AllocationStatusHistory(Base):
    """Immutable history of allocation status changes."""

    __tablename__ = "allocation_status_history"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    allocation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("allocations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    from_status: Mapped[AllocationStatus | None] = mapped_column(
        Enum(AllocationStatus, native_enum=False), nullable=True
    )
    to_status: Mapped[AllocationStatus] = mapped_column(
        Enum(AllocationStatus, native_enum=False), nullable=False
    )

    # Actor who triggered the transition
    actor_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Reason for transition (required for rejections/cancellations)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Additional metadata (renamed from 'metadata' to avoid SQLAlchemy reserved name)
    meta: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationship back to allocation
    allocation: Mapped[Allocation] = relationship(
        back_populates="status_history"
    )

    __table_args__ = (
        Index("ix_allocation_status_history_allocation", "allocation_id"),
        Index("ix_allocation_status_history_created", "created_at"),
    )


# ════════════════════════════════════════════════════════════════════════
# DTOs for API layer
# ═══════════════════════════════════════════════════════════════════════

from pydantic import BaseModel, ConfigDict, Field


class AllocationStatusHistoryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    allocation_id: UUID
    from_status: AllocationStatus | None
    to_status: AllocationStatus
    actor_id: UUID | None
    reason: str | None
    meta: dict[str, Any]
    created_at: datetime


class AllocationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    proposal_id: UUID
    organization_id: UUID
    batch_id: UUID
    request_id: UUID
    request_item_id: UUID
    quantity: int
    unit_of_measure: str
    status: AllocationStatus
    approved_by: UUID | None
    approved_at: datetime | None
    rejection_reason: str | None
    reserved_at: datetime | None
    reservation_failure_reason: str | None
    quantity_fulfilled: int
    fulfilled_at: datetime | None
    cancelled_at: datetime | None
    cancelled_by: UUID | None
    cancellation_reason: str | None
    expires_at: datetime | None
    stale_at: datetime | None
    meta: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    status_history: list[AllocationStatusHistoryDTO] = []


class AllocationListDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    proposal_id: UUID
    organization_id: UUID
    batch_id: UUID
    request_id: UUID
    request_item_id: UUID
    quantity: int
    unit_of_measure: str
    status: AllocationStatus
    created_at: datetime
    updated_at: datetime


class AllocationApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class AllocationRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=500, description="Reason for rejection")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class AllocationCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=500, description="Reason for cancellation")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class AllocationListResponse(BaseModel):
    items: list[AllocationListDTO]
    total: int
    limit: int
    offset: int
