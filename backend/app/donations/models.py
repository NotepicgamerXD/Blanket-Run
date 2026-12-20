"""Donation models - Donations and donation items.

These are canonical shared models for donation management.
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
from app.common.models import Item, ItemCategory, UnitOfMeasure


class DonationStatus(PyEnum):
    """Donation lifecycle states."""

    PENDING = "pending"
    SCHEDULED = "scheduled"
    IN_TRANSIT = "in_transit"
    RECEIVED = "received"
    VERIFIED = "verified"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class DonationPriority(PyEnum):
    """Donation priority levels."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class Donation(Base):
    """Donation from a donor."""

    __tablename__ = "donations"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    donation_number: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[DonationStatus] = mapped_column(
        Enum(DonationStatus, native_enum=False),
        nullable=False,
        default=DonationStatus.PENDING,
        index=True,
    )

    priority: Mapped[DonationPriority] = mapped_column(
        Enum(DonationPriority, native_enum=False),
        nullable=False,
        default=DonationPriority.NORMAL,
    )

    # Donor info
    donor_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    donor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    donor_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    donor_organization: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Logistics
    scheduled_pickup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_pickup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Pickup location
    pickup_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    pickup_contact_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pickup_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Metadata
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # Actor tracking
    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False,
    )
    received_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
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
    items: Mapped[list["DonationItem"]] = relationship(
        back_populates="donation",
        cascade="all, delete-orphan",
        order_by="DonationItem.created_at",
    )

    __table_args__ = (
        Index("ix_donations_org_status", "organization_id", "status"),
        Index("ix_donations_org_created", "organization_id", "created_at"),
        Index("ix_donations_status", "status"),
    )


class DonationItem(Base):
    """Individual item within a donation."""

    __tablename__ = "donation_items"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    donation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("donations.id", ondelete="CASCADE"),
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

    # Item details (denormalized for snapshot)
    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[ItemCategory] = mapped_column(
        Enum(ItemCategory, native_enum=False),
        nullable=False,
    )
    unit_of_measure: Mapped[UnitOfMeasure] = mapped_column(
        Enum(UnitOfMeasure, native_enum=False),
        nullable=False,
    )

    # Quantities
    quantity_pledged: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity_verified: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Condition
    condition_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_damaged: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_expired: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Specifications
    specifications: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # Metadata
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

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
    donation: Mapped["Donation"] = relationship(back_populates="items")

    __table_args__ = (
        Index("ix_donation_items_donation", "donation_id"),
        Index("ix_donation_items_sku", "sku"),
        Index("ix_donation_items_category", "category"),
    )