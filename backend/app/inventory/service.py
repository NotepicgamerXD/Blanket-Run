"""Inventory service - Batch management, reservations, and movements."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Sequence
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.models import coerce_item_category, coerce_unit_of_measure
from app.inventory.models import (
    InventoryBatch,
    InventoryBatchStatus,
    InventoryMovement,
    MovementType,
)
from app.shared.contracts import (
    InventoryBatchProtocol,
    InventoryBatchRepository,
    InventoryMovementRepository,
    MovementType as ContractMovementType,
)


class InventoryError(Exception):
    """Base inventory error."""

    def __init__(self, message: str, code: str = "INVENTORY_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message)


class BatchNotFoundError(InventoryError):
    """Batch not found."""

    def __init__(self, batch_id: UUID):
        super().__init__(
            f"Inventory batch {batch_id} not found",
            "BATCH_NOT_FOUND",
            {"batch_id": str(batch_id)},
        )


class InsufficientStockError(InventoryError):
    """Insufficient stock for operation."""

    def __init__(self, message: str, available: int, requested: int):
        super().__init__(
            message,
            "INSUFFICIENT_STOCK",
            {"available": available, "requested": requested},
        )


class InvalidBatchStateError(InventoryError):
    """Invalid batch state for operation."""

    def __init__(self, batch_id: UUID, current_status: str, required_status: str):
        super().__init__(
            f"Batch {batch_id} is in {current_status} state, required: {required_status}",
            "INVALID_BATCH_STATE",
            {"batch_id": str(batch_id), "current_status": current_status, "required_status": required_status},
        )


class InventoryService(InventoryBatchRepository, InventoryMovementRepository):
    """Service for managing inventory batches and movements."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # ═══════════════════════════════════════════════════════════════════════
    # Batch Management
    # ═══════════════════════════════════════════════════════════════════════

    async def create_batch(
        self,
        organization_id: UUID,
        sku: str,
        name: str,
        category: str,
        unit_of_measure: str,
        quantity_total: int,
        quantity_available: int | None = None,
        location: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        expiration_date: date | None = None,
        received_date: date | None = None,
        item_id: UUID | None = None,
        name_override: str | None = None,
        category_override: str | None = None,
        unit_of_measure_override: str | None = None,
        meta: dict | None = None,
        actor_id: UUID | None = None,
    ) -> InventoryBatch:
        """Create a new inventory batch (e.g., from donation receipt)."""
        if quantity_total < 0:
            raise InventoryError("Quantity total cannot be negative", "INVALID_QUANTITY")

        # Default available = total if not specified
        if quantity_available is None:
            quantity_available = quantity_total

        if quantity_available > quantity_total:
            raise InventoryError("Available quantity cannot exceed total", "INVALID_QUANTITY")

        try:
            category_enum = coerce_item_category(category_override or category)
            uom_enum = coerce_unit_of_measure(unit_of_measure_override or unit_of_measure)
        except (KeyError, ValueError) as exc:
            raise InventoryError(f"Invalid category or unit of measure: {exc}", "INVALID_ITEM_META")

        batch = InventoryBatch(
            organization_id=organization_id,
            sku=sku,
            name=name_override or name,
            category=category_enum,
            unit_of_measure=uom_enum,
            quantity_total=quantity_total,
            quantity_available=quantity_available,
            quantity_reserved=0,
            quantity_in_transit=0,
            quantity_delivered=0,
            status=InventoryBatchStatus.AVAILABLE,
            location=location,
            latitude=latitude,
            longitude=longitude,
            expiration_date=expiration_date,
            received_date=received_date or date.today(),
            item_id=item_id,
            meta=meta or {},
        )

        self.session.add(batch)
        await self.session.flush()

        # Create RECEIVED movement
        movement = InventoryMovement(
            batch_id=batch.id,
            organization_id=organization_id,
            type=MovementType.RECEIVED,
            quantity=quantity_total,
            quantity_before=0,
            quantity_after=quantity_total,
            reference_type="batch_creation",
            reference_id=batch.id,
            actor_id=actor_id or UUID(int=0),
            notes=f"Initial receipt of {quantity_total} units",
        )
        self.session.add(movement)

        await self.session.commit()
        await self.session.refresh(batch)
        return batch

    async def get_batch(self, organization_id: UUID, batch_id: UUID) -> InventoryBatch | None:
        """Get a batch by ID within an organization."""
        stmt = select(InventoryBatch).where(
            InventoryBatch.id == batch_id,
            InventoryBatch.organization_id == organization_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_batch(
        self,
        organization_id: UUID,
        batch_id: UUID,
        name: str | None = None,
        category: str | None = None,
        location: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        expiration_date: date | None = None,
        meta: dict | None = None,
        actor_id: UUID | None = None,
    ) -> InventoryBatch:
        """Update batch metadata."""
        batch = await self.get_batch(organization_id, batch_id)
        if not batch:
            raise BatchNotFoundError(batch_id)

        if name is not None:
            batch.name = name
        if category is not None:
            batch.category = category
        if location is not None:
            batch.location = location
        if latitude is not None:
            batch.latitude = latitude
        if longitude is not None:
            batch.longitude = longitude
        if expiration_date is not None:
            batch.expiration_date = expiration_date
        if meta is not None:
            batch.meta = meta

        batch.updated_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(batch)
        return batch

    async def adjust_quantity(
        self,
        organization_id: UUID,
        batch_id: UUID,
        adjustment: int,
        reason: str,
        actor_id: UUID,
        reference_type: str | None = None,
        reference_id: UUID | None = None,
    ) -> InventoryBatch:
        """Adjust batch quantity (positive or negative)."""
        if adjustment == 0:
            raise InventoryError("Adjustment must be non-zero", "INVALID_ADJUSTMENT")

        stmt = select(InventoryBatch).where(
            InventoryBatch.id == batch_id,
            InventoryBatch.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise BatchNotFoundError(batch_id)

        new_total = batch.quantity_total + adjustment
        new_available = batch.quantity_available + adjustment

        if new_total < 0 or new_available < 0:
            raise InsufficientStockError(
                "Adjustment would result in negative quantity",
                available=batch.quantity_available,
                requested=abs(adjustment) if adjustment < 0 else 0,
            )

        quantity_before_total = batch.quantity_total
        quantity_before_available = batch.quantity_available

        batch.quantity_total = new_total
        batch.quantity_available = new_available
        batch.updated_at = datetime.utcnow()

        # Create ADJUSTMENT movement
        movement = InventoryMovement(
            batch_id=batch.id,
            organization_id=organization_id,
            type=MovementType.ADJUSTMENT,
            quantity=adjustment,
            quantity_before=quantity_before_available,
            quantity_after=batch.quantity_available,
            reference_type="adjustment",
            reference_id=batch.id,
            actor_id=actor_id,
            notes=f"Adjustment: {reason}",
        )
        self.session.add(movement)

        await self.session.commit()
        await self.session.refresh(batch)
        return batch

    # ═══════════════════════════════════════════════════════════════════════
    # Reservations
    # ═══════════════════════════════════════════════════════════════════════

    async def reserve_quantity(
        self,
        organization_id: UUID,
        batch_id: UUID,
        quantity: int,
        actor_id: UUID,
        reference_type: str = "allocation",
        reference_id: UUID | None = None,
    ) -> InventoryBatch:
        """Reserve quantity from available stock."""
        if quantity <= 0:
            raise InventoryError("Reservation quantity must be positive", "INVALID_QUANTITY")

        stmt = select(InventoryBatch).where(
            InventoryBatch.id == batch_id,
            InventoryBatch.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise BatchNotFoundError(batch_id)

        if batch.status != InventoryBatchStatus.AVAILABLE:
            raise InvalidBatchStateError(batch_id, batch.status.value, InventoryBatchStatus.AVAILABLE.value)

        if batch.quantity_available < quantity:
            raise InsufficientStockError(
                f"Insufficient available stock: {batch.quantity_available} < {quantity}",
                available=batch.quantity_available,
                requested=quantity,
            )

        quantity_before_available = batch.quantity_available
        quantity_before_reserved = batch.quantity_reserved

        batch.quantity_available -= quantity
        batch.quantity_reserved += quantity
        batch.updated_at = datetime.utcnow()

        # Create RESERVED movement
        movement = InventoryMovement(
            batch_id=batch.id,
            organization_id=organization_id,
            type=MovementType.RESERVED,
            quantity=-quantity,  # Negative for outbound
            quantity_before=quantity_before_available,
            quantity_after=batch.quantity_available,
            reference_type="reservation",
            reference_id=reference_id,
            actor_id=actor_id,
            notes=f"Reserved {quantity} units",
        )
        self.session.add(movement)

        await self.session.commit()
        await self.session.refresh(batch)
        return batch

    async def release_reservation(
        self,
        organization_id: UUID,
        batch_id: UUID,
        quantity: int,
        actor_id: UUID,
        reference_type: str = "allocation",
        reference_id: UUID | None = None,
    ) -> InventoryBatch:
        """Release reserved quantity back to available."""
        if quantity <= 0:
            raise InventoryError("Release quantity must be positive", "INVALID_QUANTITY")

        stmt = select(InventoryBatch).where(
            InventoryBatch.id == batch_id,
            InventoryBatch.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise BatchNotFoundError(batch_id)

        if batch.quantity_reserved < quantity:
            raise InventoryError(
                f"Cannot release {quantity}, only {batch.quantity_reserved} reserved",
                "INSUFFICIENT_RESERVED",
                {"reserved": batch.quantity_reserved, "requested": quantity},
            )

        quantity_before_reserved = batch.quantity_reserved
        quantity_before_available = batch.quantity_available

        batch.quantity_reserved -= quantity
        batch.quantity_available += quantity
        batch.updated_at = datetime.utcnow()

        # Create RESERVATION_RELEASED movement
        movement = InventoryMovement(
            batch_id=batch.id,
            organization_id=organization_id,
            type=MovementType.RESERVATION_RELEASED,
            quantity=quantity,  # Positive for inbound
            quantity_before=quantity_before_available,
            quantity_after=batch.quantity_available,
            reference_type="reservation_release",
            reference_id=reference_id,
            actor_id=actor_id,
            notes=f"Released {quantity} units from reservation",
        )
        self.session.add(movement)

        await self.session.commit()
        await self.session.refresh(batch)
        return batch

    # ═══════════════════════════════════════════════════════════════════════
    # Pickup / Delivery / Return
    # ═══════════════════════════════════════════════════════════════════════

    async def pickup_quantity(
        self,
        organization_id: UUID,
        batch_id: UUID,
        quantity: int,
        actor_id: UUID,
        reference_type: str = "delivery_task",
        reference_id: UUID | None = None,
    ) -> InventoryBatch:
        """Record pickup of reserved inventory (reserved -> in_transit)."""
        if quantity <= 0:
            raise InventoryError("Pickup quantity must be positive", "INVALID_QUANTITY")

        stmt = select(InventoryBatch).where(
            InventoryBatch.id == batch_id,
            InventoryBatch.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise BatchNotFoundError(batch_id)

        if batch.quantity_reserved < quantity:
            raise InsufficientStockError(
                f"Cannot pickup {quantity}, only {batch.quantity_reserved} reserved",
                available=batch.quantity_reserved,
                requested=quantity,
            )

        quantity_before_reserved = batch.quantity_reserved
        quantity_before_in_transit = batch.quantity_in_transit

        batch.quantity_reserved -= quantity
        batch.quantity_in_transit += quantity
        batch.updated_at = datetime.utcnow()

        # Create PICKUP movement
        movement = InventoryMovement(
            batch_id=batch.id,
            organization_id=organization_id,
            type=MovementType.PICKUP,
            quantity=-quantity,
            quantity_before=quantity_before_reserved,
            quantity_after=batch.quantity_reserved,
            reference_type="pickup",
            reference_id=reference_id,
            actor_id=actor_id,
            notes=f"Picked up {quantity} units for delivery",
        )
        self.session.add(movement)

        await self.session.commit()
        await self.session.refresh(batch)
        return batch

    async def deliver_quantity(
        self,
        organization_id: UUID,
        batch_id: UUID,
        quantity: int,
        actor_id: UUID,
        reference_type: str = "delivery_task",
        reference_id: UUID | None = None,
    ) -> InventoryBatch:
        """Record delivery of in-transit inventory (in_transit -> delivered)."""
        if quantity <= 0:
            raise InventoryError("Delivery quantity must be positive", "INVALID_QUANTITY")

        stmt = select(InventoryBatch).where(
            InventoryBatch.id == batch_id,
            InventoryBatch.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise BatchNotFoundError(batch_id)

        if batch.quantity_in_transit < quantity:
            raise InsufficientStockError(
                f"Cannot deliver {quantity}, only {batch.quantity_in_transit} in transit",
                available=batch.quantity_in_transit,
                requested=quantity,
            )

        quantity_before_in_transit = batch.quantity_in_transit
        quantity_before_delivered = batch.quantity_delivered

        batch.quantity_in_transit -= quantity
        batch.quantity_total -= quantity
        batch.quantity_delivered += quantity
        batch.updated_at = datetime.utcnow()

        # Create DELIVERY movement
        movement = InventoryMovement(
            batch_id=batch.id,
            organization_id=organization_id,
            type=MovementType.DELIVERY,
            quantity=-quantity,
            quantity_before=quantity_before_in_transit,
            quantity_after=batch.quantity_in_transit,
            reference_type="delivery",
            reference_id=reference_id,
            actor_id=actor_id,
            notes=f"Delivered {quantity} units",
        )
        self.session.add(movement)

        await self.session.commit()
        await self.session.refresh(batch)
        return batch

    async def return_quantity(
        self,
        organization_id: UUID,
        batch_id: UUID,
        quantity: int,
        condition: str,
        actor_id: UUID,
        reference_type: str = "return",
        reference_id: UUID | None = None,
    ) -> InventoryBatch:
        """Record return of delivered inventory.
        
        Args:
            condition: 'good', 'damaged', or 'expired'
        """
        if quantity <= 0:
            raise InventoryError("Return quantity must be positive", "INVALID_QUANTITY")

        if condition not in ("good", "damaged", "expired"):
            raise InventoryError("Condition must be 'good', 'damaged', or 'expired'", "INVALID_CONDITION")

        stmt = select(InventoryBatch).where(
            InventoryBatch.id == batch_id,
            InventoryBatch.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise BatchNotFoundError(batch_id)

        if batch.quantity_delivered < quantity:
            raise InsufficientStockError(
                f"Cannot return {quantity}, only {batch.quantity_delivered} delivered",
                available=batch.quantity_delivered,
                requested=quantity,
            )

        if condition == "good":
            quantity_before_delivered = batch.quantity_delivered
            quantity_before_available = batch.quantity_available

            batch.quantity_delivered -= quantity
            batch.quantity_available += quantity
            batch.quantity_total += quantity
            batch.updated_at = datetime.utcnow()

            # Create RETURN movement (positive for inbound)
            movement = InventoryMovement(
                batch_id=batch.id,
                organization_id=organization_id,
                type=MovementType.RETURN,
                quantity=quantity,
                quantity_before=quantity_before_available,
                quantity_after=batch.quantity_available,
                reference_type="return",
                reference_id=reference_id,
                actor_id=actor_id,
                notes=f"Returned {quantity} units in good condition",
            )
            self.session.add(movement)

        elif condition == "damaged":
            quantity_before_delivered = batch.quantity_delivered

            batch.quantity_delivered -= quantity
            batch.updated_at = datetime.utcnow()

            # Create DAMAGED movement
            movement = InventoryMovement(
                batch_id=batch.id,
                organization_id=organization_id,
                type=MovementType.DAMAGED,
                quantity=-quantity,
                quantity_before=batch.quantity_delivered + quantity,
                quantity_after=batch.quantity_delivered,
                reference_type="return_damaged",
                reference_id=reference_id,
                actor_id=actor_id,
                notes=f"Returned {quantity} units damaged",
            )
            self.session.add(movement)

        elif condition == "expired":
            quantity_before_delivered = batch.quantity_delivered

            batch.quantity_delivered -= quantity
            batch.updated_at = datetime.utcnow()

            # Create EXPIRED movement
            movement = InventoryMovement(
                batch_id=batch.id,
                organization_id=organization_id,
                type=MovementType.EXPIRED,
                quantity=-quantity,
                quantity_before=batch.quantity_delivered + quantity,
                quantity_after=batch.quantity_delivered,
                reference_type="return_expired",
                reference_id=reference_id,
                actor_id=actor_id,
                notes=f"Returned {quantity} units expired",
            )
            self.session.add(movement)

        await self.session.commit()
        await self.session.refresh(batch)
        return batch

    # ═══════════════════════════════════════════════════════════════════════
    # Queries (Repository Interface Implementation)
    # ═══════════════════════════════════════════════════════════════════════

    async def get_eligible_for_optimization(
        self,
        org_id: UUID,
        *,
        categories: Sequence[str] | None = None,
        location: str | None = None,
        exclude_expired: bool = True,
        min_quantity_available: int = 1,
    ) -> Sequence[InventoryBatchProtocol]:
        """Get inventory batches eligible for optimization."""
        stmt = select(InventoryBatch).where(
            InventoryBatch.organization_id == org_id,
            InventoryBatch.status == InventoryBatchStatus.AVAILABLE,
            InventoryBatch.quantity_available >= min_quantity_available,
        )

        if categories:
            stmt = stmt.where(InventoryBatch.category.in_(categories))

        if location:
            stmt = stmt.where(InventoryBatch.location == location)

        if exclude_expired:
            stmt = stmt.where(
                (InventoryBatch.expiration_date.is_(None)) |
                (InventoryBatch.expiration_date >= date.today())
            )

        stmt = stmt.order_by(InventoryBatch.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_eligible_for_optimization_in_session(
        self,
        session,
        org_id: UUID,
        *,
        categories: Sequence[str] | None = None,
        location: str | None = None,
        exclude_expired: bool = True,
        min_quantity_available: int = 1,
    ) -> Sequence[InventoryBatchProtocol]:
        """Get inventory batches eligible for optimization using a specific session."""
        # This is a duplicate of the above but accepts a session parameter
        # In practice, the session is already available via self.session
        return await self.get_eligible_for_optimization(
            org_id=org_id,
            categories=categories,
            location=location,
            exclude_expired=exclude_expired,
            min_quantity_available=min_quantity_available,
        )

    async def get_by_ids(
        self, org_id: UUID, batch_ids: Sequence[UUID]
    ) -> Sequence[InventoryBatchProtocol]:
        """Get specific batches by IDs (for revalidation)."""
        stmt = select(InventoryBatch).where(
            InventoryBatch.organization_id == org_id,
            InventoryBatch.id.in_(batch_ids),
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_available_quantity(self, org_id: UUID, batch_id: UUID) -> int:
        """Get current available quantity for a batch."""
        stmt = select(InventoryBatch.quantity_available).where(
            InventoryBatch.id == batch_id,
            InventoryBatch.organization_id == org_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() or 0

    # ═══════════════════════════════════════════════════════════════════════
    # Movement Queries (Repository Interface Implementation)
    # ═══════════════════════════════════════════════════════════════════════

    async def list_batches(
        self,
        organization_id: UUID,
        *,
        status: InventoryBatchStatus | None = None,
        location: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[InventoryBatch]:
        """List inventory batches for an organization with optional filters."""
        stmt = select(InventoryBatch).where(InventoryBatch.organization_id == organization_id)
        if status:
            stmt = stmt.where(InventoryBatch.status == status)
        if location:
            stmt = stmt.where(InventoryBatch.location.ilike(f"%{location}%"))
        stmt = stmt.order_by(InventoryBatch.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_batch_movements(
        self, batch_id: UUID, limit: int = 100
    ) -> Sequence[InventoryMovement]:
        """Alias for get_for_batch used by inventory API routes."""
        return await self.get_for_batch(batch_id, limit=limit)

    async def get_organization_movements(
        self, organization_id: UUID, limit: int = 1000
    ) -> Sequence[InventoryMovement]:
        """Alias for get_for_organization used by inventory API routes."""
        return await self.get_for_organization(organization_id, limit=limit)

    async def get_for_batch(
        self, batch_id: UUID, *, limit: int = 100
    ) -> Sequence[InventoryMovement]:
        """Get movements for a batch."""
        stmt = select(InventoryMovement).where(
            InventoryMovement.batch_id == batch_id
        ).order_by(InventoryMovement.created_at.desc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_for_organization(
        self, org_id: UUID, *, limit: int = 1000
    ) -> Sequence[InventoryMovement]:
        """Get movements for an organization."""
        stmt = select(InventoryMovement).where(
            InventoryMovement.organization_id == org_id
        ).order_by(InventoryMovement.created_at.desc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())