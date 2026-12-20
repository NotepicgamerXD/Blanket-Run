"""Volunteer models and state machine.

This module defines the volunteer lifecycle state machine and persistence models.
Rudra owns the shared user/organization models; this module only references them via FK.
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


class VolunteerStatus(PyEnum):
    """Volunteer lifecycle statuses."""

    PENDING = "pending"
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"
    REJECTED = "rejected"


# Legal state transitions: from_status -> set of valid next statuses
VOLUNTEER_TRANSITIONS: dict[VolunteerStatus, set[VolunteerStatus]] = {
    VolunteerStatus.PENDING: {
        VolunteerStatus.ACTIVE,
        VolunteerStatus.REJECTED,
        VolunteerStatus.DEACTIVATED,
    },
    VolunteerStatus.ACTIVE: {
        VolunteerStatus.INACTIVE,
        VolunteerStatus.SUSPENDED,
        VolunteerStatus.DEACTIVATED,
    },
    VolunteerStatus.INACTIVE: {
        VolunteerStatus.ACTIVE,
        VolunteerStatus.DEACTIVATED,
    },
    VolunteerStatus.SUSPENDED: {
        VolunteerStatus.ACTIVE,
        VolunteerStatus.DEACTIVATED,
    },
    VolunteerStatus.DEACTIVATED: {},
}


def is_valid_volunteer_transition(
    from_status: VolunteerStatus, to_status: VolunteerStatus
) -> bool:
    """Check if a volunteer state transition is valid."""
    return to_status in VOLUNTEER_TRANSITIONS.get(from_status, set())


class Volunteer(Base):
    """Volunteer profile linked to Rudra's user identity."""

    __tablename__ = "volunteers"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    # Reference to Rudra's user table
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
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

    # Volunteer details
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Status
    status: Mapped[VolunteerStatus] = mapped_column(
        Enum(VolunteerStatus, native_enum=False),
        nullable=False,
        default=VolunteerStatus.PENDING,
        index=True,
    )

    # Availability
    is_available: Mapped[bool] = mapped_column(default=True, nullable=False)
    availability_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Service area / location eligibility
    service_area: Mapped[str | None] = mapped_column(String(255), nullable=True)
    latitude: Mapped[float | None] = mapped_column(nullable=True)
    longitude: Mapped[float | None] = mapped_column(nullable=True)
    max_distance_km: Mapped[float | None] = mapped_column(nullable=True)

    # Skills and capabilities
    skills: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    certifications: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    languages: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    # Availability windows (JSON array of {day, start_time, end_time})
    availability_windows: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )

    # Vehicle info (if applicable)
    has_vehicle: Mapped[bool] = mapped_column(default=False, nullable=False)
    vehicle_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    vehicle_capacity_kg: Mapped[float | None] = mapped_column(nullable=True)

    # Emergency contact
    emergency_contact_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Activation tracking
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deactivated_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    deactivation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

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
    status_history: Mapped[list["VolunteerStatusHistory"]] = relationship(
        back_populates="volunteer",
        cascade="all, delete-orphan",
        order_by="VolunteerStatusHistory.created_at",
    )

    __table_args__ = (
        Index("ix_volunteers_org_status", "organization_id", "status"),
        Index("ix_volunteers_user", "user_id"),
        Index("ix_volunteers_service_area", "service_area"),
    )


class VolunteerStatusHistory(Base):
    """Immutable history of volunteer status changes."""

    __tablename__ = "volunteer_status_history"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    volunteer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("volunteers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    from_status: Mapped[VolunteerStatus | None] = mapped_column(
        Enum(VolunteerStatus, native_enum=False), nullable=True
    )
    to_status: Mapped[VolunteerStatus] = mapped_column(
        Enum(VolunteerStatus, native_enum=False), nullable=False
    )

    # Actor who triggered the transition
    actor_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Reason for transition (required for rejections/suspensions/deactivations)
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

    # Relationship back to volunteer
    volunteer: Mapped["Volunteer"] = relationship(
        back_populates="status_history"
    )

    __table_args__ = (
        Index("ix_volunteer_status_history_volunteer", "volunteer_id"),
        Index("ix_volunteer_status_history_created", "created_at"),
    )


# ════════════════════════════════════════════════════════════════════════
# DTOs for API layer
# ═══════════════════════════════════════════════════════════════════════

from pydantic import BaseModel, ConfigDict, Field
from typing import Any
from datetime import datetime


class VolunteerStatusHistoryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    volunteer_id: UUID
    from_status: VolunteerStatus | None
    to_status: VolunteerStatus
    actor_id: UUID | None
    reason: str | None
    meta: dict[str, Any]
    created_at: datetime


class VolunteerDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    organization_id: UUID
    full_name: str
    phone: str | None
    email: str | None
    status: VolunteerStatus
    is_available: bool
    availability_notes: str | None
    service_area: str | None
    latitude: float | None
    longitude: float | None
    max_distance_km: float | None
    skills: list[str]
    certifications: list[str]
    languages: list[str]
    availability_windows: list[dict[str, Any]]
    has_vehicle: bool
    vehicle_type: str | None
    vehicle_capacity_kg: float | None
    emergency_contact_name: str | None
    emergency_contact_phone: str | None
    activated_at: datetime | None
    activated_by: UUID | None
    deactivated_at: datetime | None
    deactivated_by: UUID | None
    deactivation_reason: str | None
    meta: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    status_history: list[VolunteerStatusHistoryDTO] = []


class VolunteerListDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    organization_id: UUID
    full_name: str
    status: VolunteerStatus
    is_available: bool
    service_area: str | None
    created_at: datetime
    updated_at: datetime


class VolunteerCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID = Field(..., description="Rudra user ID")
    full_name: str = Field(..., min_length=1, max_length=255)
    phone: str | None = Field(None, max_length=32)
    email: str | None = Field(None, max_length=255)
    service_area: str | None = Field(None, max_length=255)
    latitude: float | None = None
    longitude: float | None = None
    max_distance_km: float | None = Field(None, ge=0)
    skills: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    availability_windows: list[dict[str, Any]] = Field(default_factory=list)
    has_vehicle: bool = False
    vehicle_type: str | None = Field(None, max_length=64)
    vehicle_capacity_kg: float | None = Field(None, ge=0)
    emergency_contact_name: str | None = Field(None, max_length=255)
    emergency_contact_phone: str | None = Field(None, max_length=32)
    meta: dict[str, Any] = Field(default_factory=dict)


class VolunteerUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(None, min_length=1, max_length=255)
    phone: str | None = Field(None, max_length=32)
    email: str | None = Field(None, max_length=255)
    is_available: bool | None = None
    availability_notes: str | None = None
    service_area: str | None = Field(None, max_length=255)
    latitude: float | None = None
    longitude: float | None = None
    max_distance_km: float | None = Field(None, ge=0)
    skills: list[str] | None = None
    certifications: list[str] | None = None
    languages: list[str] | None = None
    availability_windows: list[dict[str, Any]] | None = None
    has_vehicle: bool | None = None
    vehicle_type: str | None = Field(None, max_length=64)
    vehicle_capacity_kg: float | None = Field(None, ge=0)
    emergency_contact_name: str | None = Field(None, max_length=255)
    emergency_contact_phone: str | None = Field(None, max_length=32)
    meta: dict[str, Any] | None = None


class VolunteerActivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class VolunteerDeactivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=500, description="Reason for deactivation")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class VolunteerSuspendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=500, description="Reason for suspension")
    idempotency_key: str | None = Field(None, description="Idempotency key for duplicate protection")


class VolunteerListResponse(BaseModel):
    items: list[VolunteerListDTO]
    total: int
    limit: int
    offset: int