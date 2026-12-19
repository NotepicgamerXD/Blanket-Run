"""Test-only reference models for Rudra-owned entities.

These models are defined here for integration testing purposes only.
In production, Rudra provides the actual implementations in app.shared.models.
These models should NOT be used in production code.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum as PyEnum
from typing import Any
from uuid import UUID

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
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Re-export optimization models for test convenience
from app.optimization.persistence.models import (
    OptimizationRun,
    OptimizationRunStatus,
    OptimizationSnapshot,
    ProposedAllocation,
    ProposedAllocationStatus,
)


class Base(DeclarativeBase):
    """Base class for test models."""

    pass


class InventoryBatchStatus(PyEnum):
    """Inventory batch lifecycle states (mirrors shared contract)."""
    AVAILABLE = "available"
    RESERVED = "reserved"
    DEPLETED = "depleted"
    EXPIRED = "expired"
    QUARANTINED = "quarantined"


class MovementType(PyEnum):
    """Inventory movement types for audit trail."""
    RECEIPT = "receipt"
    RESERVATION = "reservation"
    RESERVATION_RELEASE = "reservation_release"
    PICKUP = "pickup"
    DELIVERY = "delivery"
    RETURN = "return"
    ADJUSTMENT = "adjustment"
    EXPIRATION = "expiration"
    DAMAGE = "damage"


class InventoryBatch(Base):
    """Inventory batch - test reference implementation."""
    __tablename__ = "inventory_batches"
    
    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    
    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    unit_of_measure: Mapped[str] = mapped_column(String(32), nullable=False)
    
    quantity_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity_available: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity_reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity_in_transit: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity_delivered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    
    status: Mapped[InventoryBatchStatus] = mapped_column(
        Enum(InventoryBatchStatus, native_enum=False),
        nullable=False,
        default=InventoryBatchStatus.AVAILABLE,
        index=True,
    )
    
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expiration_date: Mapped[date | None] = mapped_column(nullable=True, index=True)
    received_date: Mapped[date] = mapped_column(nullable=False)
    
    meta: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    
    __table_args__ = (
        Index("ix_inventory_batches_org_status", "organization_id", "status"),
        Index("ix_inventory_batches_org_sku", "organization_id", "sku"),
        Index("ix_inventory_batches_expiration", "expiration_date"),
    )


class InventoryMovement(Base):
    """Immutable inventory movement record - test reference implementation."""
    __tablename__ = "inventory_movements"
    
    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    
    batch_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("inventory_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    type: Mapped[MovementType] = mapped_column(
        Enum(MovementType, native_enum=False),
        nullable=False,
        index=True,
    )
    
    # Signed quantity: positive for inbound, negative for outbound
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Quantities before and after for audit
    quantity_before: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_after: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Reference to allocation, request, etc.
    reference_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reference_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    
    # Actor who caused the movement
    actor_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False,
    )
    
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    
    __table_args__ = (
        Index("ix_inventory_movements_batch_created", "batch_id", "created_at"),
        Index("ix_inventory_movements_org_created", "organization_id", "created_at"),
        Index("ix_inventory_movements_reference", "reference_type", "reference_id"),
    )


class RequestStatus(PyEnum):
    DRAFT = "draft"
    OPEN = "open"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    CLOSED = "closed"


class RequestPriority(PyEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class ResourceRequest(Base):
    """Resource request - test reference implementation."""
    __tablename__ = "requests"
    
    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    
    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    request_number: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, native_enum=False),
        nullable=False,
        default=RequestStatus.DRAFT,
        index=True,
    )
    
    priority: Mapped[RequestPriority] = mapped_column(
        Enum(RequestPriority, native_enum=False),
        nullable=False,
        default=RequestPriority.NORMAL,
    )
    
    needed_by: Mapped[date | None] = mapped_column(nullable=True)
    delivery_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    
    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False,
    )
    approved_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    
    __table_args__ = (
        Index("ix_requests_org_status", "organization_id", "status"),
        Index("ix_requests_org_created", "organization_id", "created_at"),
    )


class RequestItem(Base):
    """Request item - test reference implementation."""
    __tablename__ = "request_items"
    
    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    
    request_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    unit_of_measure: Mapped[str] = mapped_column(String(32), nullable=False)
    
    quantity_requested: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_fulfilled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    
    specifications: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    
    is_fulfilled: Mapped[bool] = mapped_column(nullable=False, default=False)
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    
    __table_args__ = (
        Index("ix_request_items_request", "request_id"),
    )