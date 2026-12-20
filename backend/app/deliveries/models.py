"""Delivery models and state machine.

This module defines the delivery lifecycle state machine and persistence models.
References Rudra's shared models and allocation models via FK.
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
from app.allocations.models import Allocation


class DeliveryStatus(PyEnum):
    """Delivery lifecycle statuses."""

    CREATED = "created"
    ASSIGNED = "assigned"
    ACCEPTED = "accepted"
    PICKUP_READY = "pickup_ready"
    PICKED_UP = "picked_up"
    IN_TRANSIT = "in_transit"
    PARTIALLY_DELIVERED = "partially_delivered"
    DELIVERED = "delivered"
    ASSIGNMENT_REJECTED = "assignment_rejected"
    REASSIGNMENT_REQUIRED = "reassignment_required"
    FAILED = "failed"
    CANCELLED = "cancelled"
    DISCREPANCY_REPORTED = "discrepancy_reported"
    RETURN_INITIATED = "return_initiated"
    RETURNED = "returned"


# Legal state transitions: from_status -> set of valid next statuses
DELIVERY_TRANSITIONS: dict[DeliveryStatus, set[DeliveryStatus]] = {
    DeliveryStatus.CREATED: {
        DeliveryStatus.ASSIGNED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.ASSIGNED: {
        DeliveryStatus.ACCEPTED,
        DeliveryStatus.ASSIGNMENT_REJECTED,
        DeliveryStatus.REASSIGNMENT_REQUIRED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.ACCEPTED: {
        DeliveryStatus.PICKUP_READY,
        DeliveryStatus.REASSIGNMENT_REQUIRED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.PICKUP_READY: {
        DeliveryStatus.PICKED_UP,
        DeliveryStatus.REASSIGNMENT_REQUIRED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.PICKED_UP: {
        DeliveryStatus.IN_TRANSIT,
        DeliveryStatus.DISCREPANCY_REPORTED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.IN_TRANSIT: {
        DeliveryStatus.PARTIALLY_DELIVERED,
        DeliveryStatus.DELIVERED,
        DeliveryStatus.FAILED,
        DeliveryStatus.DISCREPANCY_REPORTED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.PARTIALLY_DELIVERED: {
        DeliveryStatus.DELIVERED,
        DeliveryStatus.FAILED,
        DeliveryStatus.DISCREPANCY_REPORTED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.DELIVERED: {},
    DeliveryStatus.ASSIGNMENT_REJECTED: {
        DeliveryStatus.REASSIGNMENT_REQUIRED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.REASSIGNMENT_REQUIRED: {
        DeliveryStatus.ASSIGNED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.FAILED: {
        DeliveryStatus.RETURN_INITIATED,
        DeliveryStatus.DISCREPANCY_REPORTED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.CANCELLED: {},
    DeliveryStatus.DISCREPANCY_REPORTED: {
        DeliveryStatus.RETURN_INITIATED,
        DeliveryStatus.IN_TRANSIT,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.RETURN_INITIATED: {
        DeliveryStatus.RETURNED,
        DeliveryStatus.CANCELLED,
    },
    DeliveryStatus.RETURNED: {},
}


def is_valid_delivery_transition(
    from_status: DeliveryStatus, to_status: DeliveryStatus
) -> bool:
    """Check if a delivery state transition is valid."""
    return to_status in DELIVERY_TRANSITIONS.get(from_status, set())


class DeliveryTask(Base):
    """Delivery task linked to an allocation."""

    __tablename__ = "delivery_tasks"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    # Organization scoping (FK to Rudra's organizations table)
    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Reference to allocation
    allocation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("allocations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # Request references (for convenience, redundant with allocation)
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

    # Volunteer assignment (FK to Rudra's users table)
    assigned_volunteer_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Delivery details
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_of_measure: Mapped[str] = mapped_column(String(32), nullable=False)

    # Pickup location (from inventory batch location or override)
    pickup_location: Mapped[str | None] = mapped_column(String(500), nullable=True)
    pickup_latitude: Mapped[float | None] = mapped_column(nullable=True)
    pickup_longitude: Mapped[float | None] = mapped_column(nullable=True)
    pickup_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    pickup_contact_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pickup_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Delivery destination
    delivery_address: Mapped[str] = mapped_column(String(500), nullable=False)
    delivery_latitude: Mapped[float | None] = mapped_column(nullable=True)
    delivery_longitude: Mapped[float | None] = mapped_column(nullable=True)
    delivery_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_contact_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    delivery_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Status
    status: Mapped[DeliveryStatus] = mapped_column(
        Enum(DeliveryStatus, native_enum=False),
        nullable=False,
        default=DeliveryStatus.CREATED,
        index=True,
    )

    # Quantities tracking
    quantity_picked_up: Mapped[int] = mapped_column(Integer, default=0)
    quantity_delivered: Mapped[int] = mapped_column(Integer, default=0)
    quantity_returned: Mapped[int] = mapped_column(Integer, default=0)
    quantity_failed: Mapped[int] = mapped_column(Integer, default=0)

    # Timestamps
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pickup_ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    in_transit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Failure / discrepancy tracking
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    discrepancy_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    discrepancy_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Return tracking
    return_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    return_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    return_confirmed_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Actor tracking
    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False,
    )
    assigned_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_updated_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Metadata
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
    allocation: Mapped["Allocation"] = relationship(
        backref="delivery_task"
    )
    status_history: Mapped[list["DeliveryStatusHistory"]] = relationship(
        back_populates="delivery_task",
        cascade="all, delete-orphan",
        order_by="DeliveryStatusHistory.created_at",
    )

    __table_args__ = (
        Index("ix_delivery_tasks_org_status", "organization_id", "status"),
        Index("ix_delivery_tasks_volunteer", "assigned_volunteer_id"),
        Index("ix_delivery_tasks_allocation", "allocation_id"),
        Index("ix_delivery_tasks_status_created", "status", "created_at"),
    )


class DeliveryStatusHistory(Base):
    """Immutable history of delivery status changes."""

    __tablename__ = "delivery_status_history"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    delivery_task_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("delivery_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    from_status: Mapped[DeliveryStatus | None] = mapped_column(
        Enum(DeliveryStatus, native_enum=False), nullable=True
    )
    to_status: Mapped[DeliveryStatus] = mapped_column(
        Enum(DeliveryStatus, native_enum=False), nullable=False
    )

    # Actor who triggered the transition
    actor_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Reason for transition (required for rejections/failures/cancellations)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Additional metadata
    meta: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationship back to delivery task
    delivery_task: Mapped["DeliveryTask"] = relationship(
        back_populates="status_history"
    )

    __table_args__ = (
        Index("ix_delivery_status_history_task", "delivery_task_id"),
        Index("ix_delivery_status_history_created", "created_at"),
    )


# ═════════════════════════════════════════════════════════════════════════
# DTOs for API layer
# ════════════════════════════════════════════════════════════════════════

from pydantic import BaseModel, ConfigDict, Field
from typing import Any
from datetime import datetime


class DeliveryStatusHistoryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    delivery_task_id: UUID
    from_status: DeliveryStatus | None
    to_status: DeliveryStatus
    actor_id: UUID | None
    reason: str | None
    meta: dict[str, Any]
    created_at: datetime


class DeliveryTaskDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    allocation_id: UUID
    request_id: UUID
    request_item_id: UUID
    assigned_volunteer_id: UUID | None
    quantity: int
    unit_of_measure: str
    pickup_location: str | None
    pickup_latitude: float | None
    pickup_longitude: float | None
    pickup_instructions: str | None
    pickup_contact_name: str | None
    pickup_contact_phone: str | None
    delivery_address: str
    delivery_latitude: float | None
    delivery_longitude: float | None
    delivery_instructions: str | None
    delivery_contact_name: str | None
    delivery_contact_phone: str | None
    status: DeliveryStatus
    quantity_picked_up: int
    quantity_delivered: int
    quantity_returned: int
    quantity_failed: int
    assigned_at: datetime | None
    accepted_at: datetime | None
    pickup_ready_at: datetime | None
    picked_up_at: datetime | None
    in_transit_at: datetime | None
    delivered_at: datetime | None
    failed_at: datetime | None
    cancelled_at: datetime | None
    returned_at: datetime | None
    failure_reason: str | None
    discrepancy_reason: str | None
    discrepancy_quantity: int | None
    return_reason: str | None
    return_confirmed_at: datetime | None
    return_confirmed_by: UUID | None
    created_by: UUID
    assigned_by: UUID | None
    last_updated_by: UUID | None
    meta: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    status_history: list[DeliveryStatusHistoryDTO] = []


class DeliveryTaskListDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    allocation_id: UUID
    request_id: UUID
    request_item_id: UUID
    assigned_volunteer_id: UUID | None
    quantity: int
    unit_of_measure: str
    status: DeliveryStatus
    created_at: datetime
    updated_at: datetime


class DeliveryTaskCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allocation_id: UUID = Field(..., description="Allocation ID to create delivery for")
    quantity: int = Field(..., gt=0, description="Quantity to deliver")
    unit_of_measure: str = Field(..., min_length=1, max_length=32)
    pickup_location: str | None = Field(None, max_length=500)
    pickup_latitude: float | None = None
    pickup_longitude: float | None = None
    pickup_instructions: str | None = None
    pickup_contact_name: str | None = Field(None, max_length=255)
    pickup_contact_phone: str | None = Field(None, max_length=32)
    delivery_address: str = Field(..., min_length=1, max_length=500)
    delivery_latitude: float | None = None
    delivery_longitude: float | None = None
    delivery_instructions: str | None = None
    delivery_contact_name: str | None = Field(None, max_length=255)
    delivery_contact_phone: str | None = Field(None, max_length=32)
    meta: dict[str, Any] = Field(default_factory=dict)


class DeliveryAssignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    volunteer_id: UUID = Field(..., description="Volunteer user ID to assign")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryAcceptRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accept: bool = Field(..., description="True to accept, False to reject")
    reason: str | None = Field(None, max_length=500, description="Reason if rejecting")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryPickupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(..., gt=0, description="Quantity picked up")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(..., gt=0, description="Quantity delivered")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryFailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=500, description="Reason for failure")
    quantity_failed: int = Field(..., ge=0, description="Quantity that failed")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryDiscrepancyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=500, description="Reason for discrepancy")
    quantity: int = Field(..., gt=0, description="Discrepancy quantity")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryReturnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(..., gt=0, description="Quantity being returned")
    reason: str = Field(..., min_length=1, max_length=500, description="Reason for return")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryReturnConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(..., gt=0, description="Quantity confirmed returned")
    condition: str = Field(..., description="Condition: 'good', 'damaged', 'expired'")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryReassignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    volunteer_id: UUID = Field(..., description="New volunteer user ID")
    reason: str = Field(..., min_length=1, max_length=500, description="Reason for reassignment")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=500, description="Reason for cancellation")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class DeliveryListResponse(BaseModel):
    items: list[DeliveryTaskListDTO]
    total: int
    limit: int
    offset: int