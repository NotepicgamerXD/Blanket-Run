import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, func, Index, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.enums import InventoryCondition, InventoryState, MovementReason
from app.common.models import Item, Unit
from app.core.database import Base

if TYPE_CHECKING:
    from app.auth.models import Location, Organization


class InventoryBatch(Base):
    __tablename__ = 'inventory_batches'

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('organizations.id', ondelete='RESTRICT'), nullable=False)
    location_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('locations.id', ondelete='RESTRICT'), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('items.id', ondelete='RESTRICT'), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('units.id', ondelete='RESTRICT'), nullable=False)
    condition: Mapped[InventoryCondition] = mapped_column(Enum(InventoryCondition, native_enum=False), default=InventoryCondition.NEW, nullable=False)
    state: Mapped[InventoryState] = mapped_column(Enum(InventoryState, native_enum=False), default=InventoryState.AVAILABLE, nullable=False)
    expiry_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provenance: Mapped[str | None] = mapped_column(String(500), nullable=True)  # donation reference, supplier, etc.
    
    # Quantities
    on_hand: Mapped[int] = mapped_column(default=0, nullable=False)
    reserved: Mapped[int] = mapped_column(default=0, nullable=False)
    in_transit: Mapped[int] = mapped_column(default=0, nullable=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    organization: Mapped['Organization'] = relationship(lazy='selectin')
    location: Mapped['Location'] = relationship(lazy='selectin')
    item: Mapped['Item'] = relationship(lazy='selectin')
    unit: Mapped['Unit'] = relationship(lazy='selectin')
    movements: Mapped[list['InventoryMovement']] = relationship(back_populates='batch', lazy='selectin', cascade='all, delete-orphan')

    __table_args__ = (
        Index('ix_inventory_batches_org_item_loc', 'organization_id', 'item_id', 'location_id'),
        Index('ix_inventory_batches_expiry', 'expiry_date'),
        Index('ix_inventory_batches_state', 'state'),
        CheckConstraint('on_hand >= 0', name='ck_on_hand_nonneg'),
        CheckConstraint('reserved >= 0', name='ck_reserved_nonneg'),
        CheckConstraint('in_transit >= 0', name='ck_in_transit_nonneg'),
    )

    @property
    def available(self) -> int:
        return self.on_hand - self.reserved

    @property
    def total(self) -> int:
        return self.on_hand + self.in_transit

    @property
    def is_eligible_for_allocation(self) -> bool:
        """Check if batch can be allocated (not expired, damaged, quarantined, unverified)."""
        if self.state in (InventoryState.DAMAGED, InventoryState.QUARANTINED, InventoryState.EXPIRED, InventoryState.DEPLETED):
            return False
        if self.condition in (InventoryCondition.DAMAGED, InventoryCondition.QUARANTINED, InventoryCondition.EXPIRED):
            return False
        if self.expiry_date and self.expiry_date < datetime.now(self.expiry_date.tzinfo or __import__('datetime').timezone.utc):
            return False
        if self.available <= 0:
            return False
        return True

    def __repr__(self) -> str:
        return f'<InventoryBatch(id={self.id}, item={self.item_id}, loc={self.location_id}, on_hand={self.on_hand}, reserved={self.reserved}, state={self.state})>'


class InventoryMovement(Base):
    __tablename__ = 'inventory_movements'

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('organizations.id', ondelete='RESTRICT'), nullable=False)
    batch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey('inventory_batches.id', ondelete='RESTRICT'), nullable=False)
    reason: Mapped[MovementReason] = mapped_column(Enum(MovementReason, native_enum=False), nullable=False)
    quantity: Mapped[int] = mapped_column(nullable=False)  # positive for in, negative for out
    reference_type: Mapped[str | None] = mapped_column(String(50), nullable=True)  # 'donation', 'allocation', 'adjustment', etc.
    reference_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    from_location_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey('locations.id', ondelete='SET NULL'), nullable=True)
    to_location_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey('locations.id', ondelete='SET NULL'), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    batch: Mapped['InventoryBatch'] = relationship(back_populates='movements', lazy='selectin')
    from_location: Mapped['Location'] = relationship(foreign_keys=[from_location_id], lazy='selectin')
    to_location: Mapped['Location'] = relationship(foreign_keys=[to_location_id], lazy='selectin')

    __table_args__ = (
        Index('ix_inventory_movements_batch', 'batch_id'),
        Index('ix_inventory_movements_org_created', 'organization_id', 'created_at'),
        Index('ix_inventory_movements_reference', 'reference_type', 'reference_id'),
    )

    def __repr__(self) -> str:
        return f'<InventoryMovement(id={self.id}, batch={self.batch_id}, reason={self.reason}, qty={self.quantity})>'