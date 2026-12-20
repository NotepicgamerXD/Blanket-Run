"""Inventory models - Batches and Movements.

These are canonical shared models for inventory management.
"""

from __future__ import annotations

from datetime import date, datetime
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
    CheckConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.base import Base
from app.common.models import Item, ItemCategory, UnitOfMeasure


class InventoryBatchStatus(PyEnum):
    """Inventory batch lifecycle states."""

    AVAILABLE = "available"
    RESERVED = "reserved"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    EXPIRED = "expired"
    DAMAGED = "damaged"
    QUARANTINED = "quarantined"
    RECALLED = "recalled"


class MovementType(PyEnum):
    """Inventory movement types for audit trail."""

    RECEIVED = "received"
    RESERVED = "reserved"
    RESERVATION_RELEASED = "reservation_released"
    PICKUP = "pickup"
    DELIVERY = "delivery"
    PARTIAL_DELIVERY = "partial_delivery"
    RETURN = "return"
    ADJUSTMENT = "adjustment"
    EXPIRED = "expired"
    DAMAGED = "damaged"
    RECALLED = "recalled"


class InventoryBatch(Base):
    """Inventory batch - a lot of items received together."""

    __tablename__ = "inventory_batches"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Item reference (canonical item catalog)
    item_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Batch identification
    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[ItemCategory] = mapped_column(
        Enum(ItemCategory, native_enum=False),
        nullable=False,
        index=True,
    )
    unit_of_measure: Mapped[UnitOfMeasure] = mapped_column(
        Enum(UnitOfMeasure, native_enum=False),
        nullable=False,
    )

    # Quantity accounting
    # Total units ever received in this batch (immutable after receipt)
    quantity_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Units free for new reservations
    quantity_available: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Units committed to allocations, awaiting pickup
    quantity_reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Units picked up by volunteer, en route to delivery
    quantity_in_transit: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Units confirmed delivered to recipient (cumulative)
    quantity_delivered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Status
    status: Mapped[InventoryBatchStatus] = mapped_column(
        Enum(InventoryBatchStatus, native_enum=False),
        nullable=False,
        default=InventoryBatchStatus.AVAILABLE,
        index=True,
    )

    # Location
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    latitude: Mapped[float | None] = mapped_column(nullable=True)
    longitude: Mapped[float | None] = mapped_column(nullable=True)

    # Expiration
    expiration_date: Mapped[date | None] = mapped_column(nullable=True, index=True)
    received_date: Mapped[date] = mapped_column(nullable=False, index=True)

    # Quality/condition
    condition_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_damaged: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Metadata
    meta: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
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

    # Relationships
    item: Mapped["Item"] = relationship()
    movements: Mapped[list["InventoryMovement"]] = relationship(
        back_populates="batch",
        cascade="all, delete-orphan",
        order_by="InventoryMovement.created_at",
    )

    __table_args__ = (
        Index("ix_inventory_batches_org_status", "organization_id", "status"),
        Index("ix_inventory_batches_org_sku", "organization_id", "sku"),
        Index("ix_inventory_batches_item", "item_id"),
        Index("ix_inventory_batches_expiration", "expiration_date"),
        # Invariant: quantity_total = quantity_available + quantity_reserved + quantity_in_transit
        # (quantity_delivered is cumulative and not part of on-hand)
        CheckConstraint(
            "quantity_total = quantity_available + quantity_reserved + quantity_in_transit",
            name="ck_inventory_batches_invariant",
        ),
        CheckConstraint(
            "quantity_available >= 0 AND quantity_reserved >= 0 AND quantity_in_transit >= 0 AND quantity_delivered >= 0",
            name="ck_inventory_batches_nonnegative",
        ),
    )


class InventoryMovement(Base):
    """Immutable inventory movement record for audit trail."""

    __tablename__ = "inventory_movements"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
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

    # Reference to allocation, request, delivery, etc.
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

    # Relationships
    batch: Mapped["InventoryBatch"] = relationship(back_populates="movements")

    __table_args__ = (
        Index("ix_inventory_movements_batch_created", "batch_id", "created_at"),
        Index("ix_inventory_movements_org_created", "organization_id", "created_at"),
        Index("ix_inventory_movements_reference", "reference_type", "reference_id"),
        Index("ix_inventory_movements_type", "type"),
    )