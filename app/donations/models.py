import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.enums import DonationStatus
from app.common.models import Item, Unit
from app.core.database import Base

if TYPE_CHECKING:
    from app.auth.models import Organization, User


class Donation(Base):
    __tablename__ = 'donations'

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('organizations.id', ondelete='RESTRICT'), nullable=False)
    donor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    status: Mapped[DonationStatus] = mapped_column(Enum(DonationStatus, native_enum=False), default=DonationStatus.DRAFT, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    organization: Mapped['Organization'] = relationship(lazy='selectin')
    donor: Mapped['User | None'] = relationship(lazy='selectin')
    items: Mapped[list['DonationItem']] = relationship(back_populates='donation', lazy='selectin', cascade='all, delete-orphan')

    def __repr__(self) -> str:
        return f'<Donation(id={self.id}, org_id={self.organization_id}, status={self.status})>'


class DonationItem(Base):
    __tablename__ = 'donation_items'

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    donation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('donations.id', ondelete='CASCADE'), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('items.id', ondelete='RESTRICT'), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('units.id', ondelete='RESTRICT'), nullable=False)
    declared_quantity: Mapped[int] = mapped_column(nullable=False)
    received_quantity: Mapped[int] = mapped_column(default=0, nullable=False)
    accepted_quantity: Mapped[int] = mapped_column(default=0, nullable=False)
    rejected_quantity: Mapped[int] = mapped_column(default=0, nullable=False)
    condition: Mapped[str | None] = mapped_column(String(50), nullable=True)
    expiry_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    donation: Mapped['Donation'] = relationship(back_populates='items', lazy='selectin')
    item: Mapped['Item'] = relationship(lazy='selectin')
    unit: Mapped['Unit'] = relationship(lazy='selectin')

    def __repr__(self) -> str:
        return f'<DonationItem(id={self.id}, donation_id={self.donation_id}, item_id={self.item_id}, declared={self.declared_quantity}, accepted={self.accepted_quantity})>'