import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, func, CheckConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.enums import RequestStatus, RequestUrgency
from app.common.models import Item, Unit
from app.core.database import Base

if TYPE_CHECKING:
    from app.auth.models import Location, Organization, User


class ShelterRequest(Base):
    __tablename__ = 'shelter_requests'

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('organizations.id', ondelete='RESTRICT'), nullable=False)
    requester_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT'), nullable=False)
    delivery_location_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('locations.id', ondelete='RESTRICT'), nullable=False)
    status: Mapped[RequestStatus] = mapped_column(Enum(RequestStatus, native_enum=False), default=RequestStatus.DRAFT, nullable=False)
    urgency: Mapped[RequestUrgency] = mapped_column(Enum(RequestUrgency, native_enum=False), default=RequestUrgency.MEDIUM, nullable=False)
    required_by: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    
    # Status timestamps
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    organization: Mapped['Organization'] = relationship(lazy='selectin')
    requester: Mapped['User'] = relationship(lazy='selectin')
    delivery_location: Mapped['Location'] = relationship(lazy='selectin')
    items: Mapped[list['RequestItem']] = relationship(back_populates='request', lazy='selectin', cascade='all, delete-orphan')

    __table_args__ = (
        Index('ix_shelter_requests_org_status', 'organization_id', 'status'),
        Index('ix_shelter_requests_required_by', 'required_by'),
        Index('ix_shelter_requests_urgency', 'urgency'),
    )

    @property
    def is_active(self) -> bool:
        return self.status not in (RequestStatus.FULFILLED, RequestStatus.REJECTED, RequestStatus.CANCELLED)

    @property
    def can_be_edited(self) -> bool:
        return self.status in (RequestStatus.DRAFT, RequestStatus.SUBMITTED)

    def __repr__(self) -> str:
        return f'<ShelterRequest(id={self.id}, org_id={self.organization_id}, status={self.status}, urgency={self.urgency})>'


class RequestItem(Base):
    __tablename__ = 'request_items'

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('shelter_requests.id', ondelete='CASCADE'), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('items.id', ondelete='RESTRICT'), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('units.id', ondelete='RESTRICT'), nullable=False)
    requested_quantity: Mapped[int] = mapped_column(nullable=False)
    allocated_quantity: Mapped[int] = mapped_column(default=0, nullable=False)
    fulfilled_quantity: Mapped[int] = mapped_column(default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    request: Mapped['ShelterRequest'] = relationship(back_populates='items', lazy='selectin')
    item: Mapped['Item'] = relationship(lazy='selectin')
    unit: Mapped['Unit'] = relationship(lazy='selectin')

    __table_args__ = (
        CheckConstraint('requested_quantity > 0', name='ck_requested_qty_positive'),
        CheckConstraint('allocated_quantity >= 0', name='ck_allocated_qty_nonneg'),
        CheckConstraint('fulfilled_quantity >= 0', name='ck_fulfilled_qty_nonneg'),
        CheckConstraint('allocated_quantity <= requested_quantity', name='ck_allocated_le_requested'),
        CheckConstraint('fulfilled_quantity <= allocated_quantity', name='ck_fulfilled_le_allocated'),
    )

    @property
    def remaining_to_allocate(self) -> int:
        return self.requested_quantity - self.allocated_quantity

    @property
    def remaining_to_fulfill(self) -> int:
        return self.allocated_quantity - self.fulfilled_quantity

    @property
    def is_fully_allocated(self) -> bool:
        return self.allocated_quantity >= self.requested_quantity

    @property
    def is_fully_fulfilled(self) -> bool:
        return self.fulfilled_quantity >= self.allocated_quantity and self.allocated_quantity > 0

    def __repr__(self) -> str:
        return f'<RequestItem(id={self.id}, request_id={self.request_id}, item_id={self.item_id}, requested={self.requested_quantity}, allocated={self.allocated_quantity}, fulfilled={self.fulfilled_quantity})>'