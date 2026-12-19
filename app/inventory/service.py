import uuid
from datetime import datetime, timezone, timedelta
from typing import Any
from collections import defaultdict

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.models import Location, Organization
from app.common.enums import InventoryCondition, InventoryState, MovementReason
from app.common.models import Item, Unit
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.inventory.models import InventoryBatch, InventoryMovement

logger = get_logger(__name__)


class InventoryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_batch(
        self,
        organization_id: uuid.UUID,
        location_id: uuid.UUID,
        item_id: uuid.UUID,
        unit_id: uuid.UUID,
        on_hand: int = 0,
        condition: InventoryCondition = InventoryCondition.NEW,
        expiry_date: datetime | None = None,
        provenance: str | None = None,
    ) -> InventoryBatch:
        # Verify references
        for model, id_val, name in [
            (Organization, organization_id, 'Organization'),
            (Location, location_id, 'Location'),
            (Item, item_id, 'Item'),
            (Unit, unit_id, 'Unit'),
        ]:
            obj = await self.db.get(model, id_val)
            if not obj:
                raise NotFoundError(name, id_val)
            if hasattr(obj, 'organization_id') and obj.organization_id != organization_id:
                raise ValidationError(f'{name} does not belong to organization')

        # Check for existing batch with same org/item/location/condition/expiry
        query = select(InventoryBatch).where(
            InventoryBatch.organization_id == organization_id,
            InventoryBatch.location_id == location_id,
            InventoryBatch.item_id == item_id,
            InventoryBatch.condition == condition,
        )
        if expiry_date:
            query = query.where(InventoryBatch.expiry_date == expiry_date)
        else:
            query = query.where(InventoryBatch.expiry_date.is_(None))

        result = await self.db.execute(query)
        existing = result.scalar_one_or_none()

        if existing:
            # Merge into existing batch
            existing.on_hand += on_hand
            if provenance:
                existing.provenance = provenance
            await self.db.flush()
            await self.db.refresh(existing)
            logger.info('inventory_batch_merged', batch_id=str(existing.id), added=on_hand)
            return existing

        batch = InventoryBatch(
            organization_id=organization_id,
            location_id=location_id,
            item_id=item_id,
            unit_id=unit_id,
            on_hand=on_hand,
            condition=condition,
            expiry_date=expiry_date,
            provenance=provenance,
        )
        self.db.add(batch)
        await self.db.flush()

        # Create initial movement record
        if on_hand > 0:
            movement = InventoryMovement(
                organization_id=organization_id,
                batch_id=batch.id,
                reason=MovementReason.ADJUSTMENT_INCREASE,
                quantity=on_hand,
                reference_type='initial',
                notes=f'Initial stock: {provenance or "manual"}',
            )
            self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)
        logger.info('inventory_batch_created', batch_id=str(batch.id), on_hand=on_hand)
        return batch

    async def get_batch(self, batch_id: uuid.UUID, organization_id: uuid.UUID) -> InventoryBatch:
        result = await self.db.execute(
            select(InventoryBatch)
            .options(selectinload(InventoryBatch.item), selectinload(InventoryBatch.unit), selectinload(InventoryBatch.location))
            .where(InventoryBatch.id == batch_id, InventoryBatch.organization_id == organization_id)
        )
        batch = result.scalar_one_or_none()
        if not batch:
            raise NotFoundError('InventoryBatch', batch_id)
        return batch

    async def list_batches(
        self,
        organization_id: uuid.UUID,
        location_id: uuid.UUID | None = None,
        item_id: uuid.UUID | None = None,
        condition: InventoryCondition | None = None,
        state: InventoryState | None = None,
        eligible_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[InventoryBatch], int]:
        query = select(InventoryBatch).where(InventoryBatch.organization_id == organization_id)

        if location_id:
            query = query.where(InventoryBatch.location_id == location_id)
        if item_id:
            query = query.where(InventoryBatch.item_id == item_id)
        if condition:
            query = query.where(InventoryBatch.condition == condition)
        if state:
            query = query.where(InventoryBatch.state == state)

        # Count total
        count_query = select(func.count(InventoryBatch.id)).where(InventoryBatch.organization_id == organization_id)
        if location_id:
            count_query = count_query.where(InventoryBatch.location_id == location_id)
        if item_id:
            count_query = count_query.where(InventoryBatch.item_id == item_id)
        if condition:
            count_query = count_query.where(InventoryBatch.condition == condition)
        if state:
            count_query = count_query.where(InventoryBatch.state == state)

        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        query = query.order_by(InventoryBatch.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(query)
        batches = result.scalars().all()

        # Filter eligible if requested (done in Python due to complex logic)
        if eligible_only:
            batches = [b for b in batches if b.is_eligible_for_allocation]

        return list(batches), total

    async def add_stock(
        self,
        batch_id: uuid.UUID,
        organization_id: uuid.UUID,
        quantity: int,
        reason: MovementReason,
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        notes: str | None = None,
        created_by: uuid.UUID | None = None,
    ) -> InventoryBatch:
        if quantity <= 0:
            raise ValidationError('Quantity must be positive for stock addition')

        batch = await self.get_batch(batch_id, organization_id)

        batch.on_hand += quantity
        batch.updated_at = datetime.now(timezone.utc)

        movement = InventoryMovement(
            organization_id=organization_id,
            batch_id=batch_id,
            reason=reason,
            quantity=quantity,
            reference_type=reference_type,
            reference_id=reference_id,
            notes=notes,
            created_by=created_by,
        )
        self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)

        logger.info('stock_added', batch_id=str(batch_id), qty=quantity, reason=reason.value)
        return batch

    async def remove_stock(
        self,
        batch_id: uuid.UUID,
        organization_id: uuid.UUID,
        quantity: int,
        reason: MovementReason,
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        notes: str | None = None,
        created_by: uuid.UUID | None = None,
    ) -> InventoryBatch:
        if quantity <= 0:
            raise ValidationError('Quantity must be positive for stock removal')

        batch = await self.get_batch(batch_id, organization_id)

        if batch.on_hand < quantity:
            raise ValidationError(f'Insufficient stock: {batch.on_hand} available, requested {quantity}')

        batch.on_hand -= quantity
        batch.updated_at = datetime.now(timezone.utc)

        # Update state based on quantities
        if batch.on_hand == 0 and batch.reserved == 0 and batch.in_transit == 0:
            batch.state = InventoryState.DEPLETED
        elif batch.reserved > 0 and batch.on_hand == 0:
            batch.state = InventoryState.RESERVED
        elif batch.reserved > 0:
            batch.state = InventoryState.PARTIALLY_RESERVED
        else:
            batch.state = InventoryState.AVAILABLE

        movement = InventoryMovement(
            organization_id=organization_id,
            batch_id=batch_id,
            reason=reason,
            quantity=-quantity,
            reference_type=reference_type,
            reference_id=reference_id,
            notes=notes,
            created_by=created_by,
        )
        self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)

        logger.info('stock_removed', batch_id=str(batch_id), qty=quantity, reason=reason.value)
        return batch

    async def reserve_stock(
        self,
        batch_id: uuid.UUID,
        organization_id: uuid.UUID,
        quantity: int,
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        created_by: uuid.UUID | None = None,
    ) -> InventoryBatch:
        if quantity <= 0:
            raise ValidationError('Reservation quantity must be positive')

        batch = await self.get_batch(batch_id, organization_id)

        available = batch.on_hand - batch.reserved
        if available < quantity:
            raise ValidationError(f'Insufficient available stock: {available} available, requested {quantity}')

        batch.reserved += quantity
        batch.updated_at = datetime.now(timezone.utc)

        if batch.reserved >= batch.on_hand:
            batch.state = InventoryState.RESERVED
        else:
            batch.state = InventoryState.PARTIALLY_RESERVED

        movement = InventoryMovement(
            organization_id=organization_id,
            batch_id=batch_id,
            reason=MovementReason.RESERVATION,
            quantity=-quantity,
            reference_type=reference_type,
            reference_id=reference_id,
            notes=f'Reserved {quantity} units',
            created_by=created_by,
        )
        self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)

        logger.info('stock_reserved', batch_id=str(batch_id), qty=quantity)
        return batch

    async def release_reservation(
        self,
        batch_id: uuid.UUID,
        organization_id: uuid.UUID,
        quantity: int,
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        created_by: uuid.UUID | None = None,
    ) -> InventoryBatch:
        if quantity <= 0:
            raise ValidationError('Release quantity must be positive')

        batch = await self.get_batch(batch_id, organization_id)

        if batch.reserved < quantity:
            raise ValidationError(f'Cannot release {quantity}: only {batch.reserved} reserved')

        batch.reserved -= quantity
        batch.updated_at = datetime.now(timezone.utc)

        if batch.reserved == 0 and batch.on_hand > 0:
            batch.state = InventoryState.AVAILABLE
        elif batch.reserved > 0:
            batch.state = InventoryState.PARTIALLY_RESERVED

        movement = InventoryMovement(
            organization_id=organization_id,
            batch_id=batch_id,
            reason=MovementReason.RESERVATION,
            quantity=quantity,  # Positive because we're releasing (adding back to available)
            reference_type=reference_type,
            reference_id=reference_id,
            notes=f'Released {quantity} units from reservation',
            created_by=created_by,
        )
        self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)

        logger.info('reservation_released', batch_id=str(batch_id), qty=quantity)
        return batch

    async def pickup_stock(
        self,
        batch_id: uuid.UUID,
        organization_id: uuid.UUID,
        quantity: int,
        to_location_id: uuid.UUID | None = None,
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        created_by: uuid.UUID | None = None,
    ) -> InventoryBatch:
        if quantity <= 0:
            raise ValidationError('Pickup quantity must be positive')

        batch = await self.get_batch(batch_id, organization_id)

        if batch.reserved < quantity:
            raise ValidationError(f'Cannot pickup {quantity}: only {batch.reserved} reserved')

        batch.reserved -= quantity
        batch.in_transit += quantity
        batch.updated_at = datetime.now(timezone.utc)

        if batch.in_transit > 0 and batch.reserved == 0:
            batch.state = InventoryState.IN_TRANSIT
        elif batch.in_transit > 0:
            batch.state = InventoryState.PARTIALLY_RESERVED

        movement = InventoryMovement(
            organization_id=organization_id,
            batch_id=batch_id,
            reason=MovementReason.PICKUP,
            quantity=-quantity,
            reference_type=reference_type,
            reference_id=reference_id,
            to_location_id=to_location_id,
            notes=f'Picked up {quantity} units for delivery',
            created_by=created_by,
        )
        self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)

        logger.info('stock_picked_up', batch_id=str(batch_id), qty=quantity)
        return batch

    async def deliver_stock(
        self,
        batch_id: uuid.UUID,
        organization_id: uuid.UUID,
        quantity: int,
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        created_by: uuid.UUID | None = None,
    ) -> InventoryBatch:
        if quantity <= 0:
            raise ValidationError('Delivery quantity must be positive')

        batch = await self.get_batch(batch_id, organization_id)

        if batch.in_transit < quantity:
            raise ValidationError(f'Cannot deliver {quantity}: only {batch.in_transit} in transit')

        batch.in_transit -= quantity
        batch.updated_at = datetime.now(timezone.utc)

        if batch.in_transit == 0 and batch.reserved == 0 and batch.on_hand == 0:
            batch.state = InventoryState.DEPLETED
        elif batch.in_transit == 0:
            batch.state = InventoryState.AVAILABLE

        movement = InventoryMovement(
            organization_id=organization_id,
            batch_id=batch_id,
            reason=MovementReason.DELIVERY,
            quantity=-quantity,
            reference_type=reference_type,
            reference_id=reference_id,
            notes=f'Delivered {quantity} units',
            created_by=created_by,
        )
        self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)

        logger.info('stock_delivered', batch_id=str(batch_id), qty=quantity)
        return batch

    async def adjust_stock(
        self,
        batch_id: uuid.UUID,
        organization_id: uuid.UUID,
        adjustment: int,
        reason: MovementReason,
        notes: str | None = None,
        created_by: uuid.UUID | None = None,
    ) -> InventoryBatch:
        if adjustment == 0:
            raise ValidationError('Adjustment cannot be zero')

        batch = await self.get_batch(batch_id, organization_id)
        previous_on_hand = batch.on_hand

        new_on_hand = batch.on_hand + adjustment
        if new_on_hand < 0:
            raise ValidationError(f'Adjustment would result in negative stock: {new_on_hand}')

        batch.on_hand = new_on_hand
        batch.updated_at = datetime.now(timezone.utc)

        if batch.on_hand == 0 and batch.reserved == 0 and batch.in_transit == 0:
            batch.state = InventoryState.DEPLETED
        elif batch.reserved > 0 and batch.on_hand == 0:
            batch.state = InventoryState.RESERVED
        elif batch.reserved > 0:
            batch.state = InventoryState.PARTIALLY_RESERVED
        else:
            batch.state = InventoryState.AVAILABLE

        movement = InventoryMovement(
            organization_id=organization_id,
            batch_id=batch_id,
            reason=reason,
            quantity=adjustment,
            reference_type='adjustment',
            notes=notes or f'Stock adjustment: {adjustment:+d}',
            created_by=created_by,
        )
        self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)

        logger.info('stock_adjusted', batch_id=str(batch_id), adjustment=adjustment, reason=reason.value)
        return batch

    async def get_movements(
        self,
        organization_id: uuid.UUID,
        batch_id: uuid.UUID | None = None,
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[InventoryMovement], int]:
        query = select(InventoryMovement).where(InventoryMovement.organization_id == organization_id)

        if batch_id:
            query = query.where(InventoryMovement.batch_id == batch_id)
        if reference_type:
            query = query.where(InventoryMovement.reference_type == reference_type)
        if reference_id:
            query = query.where(InventoryMovement.reference_id == reference_id)

        count_query = select(func.count(InventoryMovement.id)).where(InventoryMovement.organization_id == organization_id)
        if batch_id:
            count_query = count_query.where(InventoryMovement.batch_id == batch_id)

        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        query = query.order_by(InventoryMovement.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(query)
        movements = result.scalars().all()

        return list(movements), total

    async def get_summary(self, organization_id: uuid.UUID) -> dict[str, Any]:
        # Overall totals
        result = await self.db.execute(
            select(
                func.count(InventoryBatch.id),
                func.sum(InventoryBatch.on_hand),
                func.sum(InventoryBatch.reserved),
                func.sum(InventoryBatch.in_transit),
            ).where(InventoryBatch.organization_id == organization_id)
        )
        totals = result.one()
        total_batches, total_on_hand, total_reserved, total_in_transit = totals
        total_available = (total_on_hand or 0) - (total_reserved or 0)

        # By condition
        cond_result = await self.db.execute(
            select(InventoryBatch.condition, func.sum(InventoryBatch.on_hand))
            .where(InventoryBatch.organization_id == organization_id)
            .group_by(InventoryBatch.condition)
        )
        by_condition = {str(c.value): int(q or 0) for c, q in cond_result.all()}

        # By state
        state_result = await self.db.execute(
            select(InventoryBatch.state, func.sum(InventoryBatch.on_hand))
            .where(InventoryBatch.organization_id == organization_id)
            .group_by(InventoryBatch.state)
        )
        by_state = {str(s.value): int(q or 0) for s, q in state_result.all()}

        # Expiring soon (30 days)
        cutoff = datetime.now(timezone.utc) + timedelta(days=30)
        exp_result = await self.db.execute(
            select(func.count(InventoryBatch.id))
            .where(
                InventoryBatch.organization_id == organization_id,
                InventoryBatch.expiry_date.is_not(None),
                InventoryBatch.expiry_date <= cutoff,
                InventoryBatch.expiry_date >= datetime.now(timezone.utc),
            )
        )
        expiring_soon = exp_result.scalar() or 0

        # Expired
        expired_result = await self.db.execute(
            select(func.count(InventoryBatch.id))
            .where(
                InventoryBatch.organization_id == organization_id,
                InventoryBatch.expiry_date.is_not(None),
                InventoryBatch.expiry_date < datetime.now(timezone.utc),
            )
        )
        expired = expired_result.scalar() or 0

        return {
            'total_batches': total_batches or 0,
            'total_on_hand': total_on_hand or 0,
            'total_reserved': total_reserved or 0,
            'total_in_transit': total_in_transit or 0,
            'total_available': total_available,
            'by_condition': by_condition,
            'by_state': by_state,
            'expiring_soon': expiring_soon,
            'expired': expired,
        }

    async def reconcile_batch(self, batch_id: uuid.UUID, organization_id: uuid.UUID) -> dict[str, Any]:
        batch = await self.get_batch(batch_id, organization_id)

        # Sum all movements for this batch
        result = await self.db.execute(
            select(func.sum(InventoryMovement.quantity))
            .where(InventoryMovement.batch_id == batch_id)
        )
        ledger_sum = result.scalar() or 0

        discrepancy = batch.on_hand - ledger_sum

        return {
            'batch_id': batch_id,
            'batch_on_hand': batch.on_hand,
            'ledger_sum': ledger_sum,
            'discrepancy': discrepancy,
            'is_reconciled': discrepancy == 0,
        }

    async def reconcile_all(self, organization_id: uuid.UUID) -> list[dict[str, Any]]:
        result = await self.db.execute(
            select(InventoryBatch.id)
            .where(InventoryBatch.organization_id == organization_id)
        )
        batch_ids = [row[0] for row in result.all()]

        discrepancies = []
        for batch_id in batch_ids:
            rec = await self.reconcile_batch(batch_id, organization_id)
            if not rec['is_reconciled']:
                discrepancies.append(rec)

        return discrepancies

    async def update_batch_condition(
        self,
        batch_id: uuid.UUID,
        organization_id: uuid.UUID,
        condition: InventoryCondition,
        notes: str | None = None,
        created_by: uuid.UUID | None = None,
    ) -> InventoryBatch:
        batch = await self.get_batch(batch_id, organization_id)

        old_condition = batch.condition
        batch.condition = condition
        batch.updated_at = datetime.now(timezone.utc)

        # Update state based on condition
        if condition in (InventoryCondition.DAMAGED, InventoryCondition.QUARANTINED, InventoryCondition.EXPIRED):
            if condition == InventoryCondition.DAMAGED:
                batch.state = InventoryState.DAMAGED
            elif condition == InventoryCondition.QUARANTINED:
                batch.state = InventoryState.QUARANTINED
            elif condition == InventoryCondition.EXPIRED:
                batch.state = InventoryState.EXPIRED

        movement = InventoryMovement(
            organization_id=organization_id,
            batch_id=batch_id,
            reason=MovementReason.DAMAGE if condition == InventoryCondition.DAMAGED else
                   MovementReason.QUARANTINE if condition == InventoryCondition.QUARANTINED else
                   MovementReason.EXPIRY,
            quantity=0,
            reference_type='condition_change',
            notes=notes or f'Condition changed from {old_condition.value} to {condition.value}',
            created_by=created_by,
        )
        self.db.add(movement)

        await self.db.flush()
        await self.db.refresh(batch)

        logger.info('batch_condition_updated', batch_id=str(batch_id), old=old_condition.value, new=condition.value)
        return batch