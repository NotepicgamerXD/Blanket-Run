"""Allocation service - approval, revalidation, reservation, and lifecycle management."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.allocations.models import (
    Allocation,
    AllocationStatus,
    AllocationStatusHistory,
    is_valid_transition,
)
from app.optimization.interfaces import (
    OptimizationError,
)
from app.optimization.persistence.models import (
    ProposedAllocation,
    ProposedAllocationStatus,
    OptimizationRun,
)
from app.shared.contracts import (
    InventoryBatchProtocol,
    InventoryBatchRepository,
    InventoryMovementRepository,
    MovementType,
    RequestRepository,
)


class AllocationError(OptimizationError):
    """Base allocation error."""

    def __init__(self, message: str, code: str = "ALLOCATION_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message, code, details)


class AllocationNotFoundError(AllocationError):
    """Allocation not found."""

    def __init__(self, allocation_id: UUID):
        super().__init__(
            f"Allocation {allocation_id} not found",
            "ALLOCATION_NOT_FOUND",
            {"allocation_id": str(allocation_id)},
        )


class ProposalNotFoundError(AllocationError):
    """Proposal not found."""

    def __init__(self, proposal_id: UUID):
        super().__init__(
            f"Proposal {proposal_id} not found",
            "PROPOSAL_NOT_FOUND",
            {"proposal_id": str(proposal_id)},
        )


class InvalidTransitionError(AllocationError):
    """Invalid state transition attempted."""

    def __init__(self, from_status: str, to_status: str):
        super().__init__(
            f"Invalid transition from {from_status} to {to_status}",
            "INVALID_TRANSITION",
            {"from_status": from_status, "to_status": to_status},
        )


class RevalidationError(AllocationError):
    """Revalidation failed."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, "REVALIDATION_FAILED", details)


class ReservationError(AllocationError):
    """Reservation failed."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, "RESERVATION_FAILED", details)


class FulfillmentError(AllocationError):
    """Fulfillment failed."""

    def __init__(self, message: str, code: str = "FULFILLMENT_FAILED", details: dict | None = None):
        super().__init__(message, code, details)


class CancellationError(AllocationError):
    """Cancellation failed."""

    def __init__(self, message: str, code: str = "CANCELLATION_FAILED", details: dict | None = None):
        super().__init__(message, code, details)


class IdempotencyConflictError(AllocationError):
    """Idempotency key conflict - same key, different request."""

    def __init__(self, key: str):
        super().__init__(
            f"Idempotency key {key} already used with different request",
            "IDEMPOTENCY_CONFLICT",
            {"idempotency_key": key},
        )


class AllocationService:
    """Service for managing allocation lifecycle with proper inventory accounting."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        inventory_repo: InventoryBatchRepository | None = None,
        request_repo: RequestRepository | None = None,
        movement_repo: InventoryMovementRepository | None = None,
    ):
        self.session = session
        self._inventory_repo = inventory_repo
        self._request_repo = request_repo
        self._movement_repo = movement_repo

    # ═════════════════════════════════════════════════════════════════════════
    # Helpers
    # ════════════════════════════════════════════════════════════════════════

    def _validate_transition(self, allocation: Allocation, new_status: AllocationStatus) -> None:
        """Validate that a status transition is legal."""
        if not is_valid_transition(allocation.status, new_status):
            raise InvalidTransitionError(allocation.status.value, new_status.value)

    async def _record_status_change(
        self,
        allocation: Allocation,
        new_status: AllocationStatus,
        actor_id: UUID,
        reason: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> None:
        """Record a status change in history."""
        history = AllocationStatusHistory(
            allocation_id=allocation.id,
            from_status=allocation.status,
            to_status=new_status,
            actor_id=actor_id,
            reason=reason,
            meta=meta or {},
        )
        self.session.add(history)
        allocation.status = new_status
        allocation.updated_at = datetime.utcnow()

    async def _check_idempotency(
        self,
        idempotency_key: str,
        operation_type: str,
        expected_payload_hash: str,
    ) -> AllocationStatusHistory | None:
        """Check if idempotency key exists and matches the request.
        
        Returns the existing history record if this is a duplicate request.
        Raises IdempotencyConflictError if key exists with different payload.
        """
        if not idempotency_key:
            return None
        
        # Check allocation status history for existing idempotency key
        stmt = select(AllocationStatusHistory).where(
            AllocationStatusHistory.meta.contains({"idempotency_key": idempotency_key})
        ).order_by(AllocationStatusHistory.created_at.desc()).limit(1)
        
        result = await self.session.execute(stmt)
        existing = result.scalar_one_or_none()
        
        if existing:
            stored_hash = existing.meta.get("payload_hash")
            if stored_hash and stored_hash != expected_payload_hash:
                raise IdempotencyConflictError(idempotency_key)
            return existing
        
        return None

    async def _create_movement(
        self,
        batch_id: UUID,
        organization_id: UUID,
        movement_type: MovementType,
        quantity: int,
        quantity_before: int,
        quantity_after: int,
        reference_type: str | None,
        reference_id: UUID | None,
        actor_id: UUID,
        notes: str | None = None,
    ) -> None:
        """Create an immutable inventory movement record."""
        # Import here to avoid circular dependency - this model is Rudra-owned
        from app.inventory.models import InventoryMovement
        
        movement = InventoryMovement(
            id=uuid4(),
            batch_id=batch_id,
            organization_id=organization_id,
            type=movement_type,
            quantity=quantity,
            quantity_before=quantity_before,
            quantity_after=quantity_after,
            reference_type=reference_type,
            reference_id=reference_id,
            actor_id=actor_id,
            notes=notes,
            created_at=datetime.utcnow(),
        )
        self.session.add(movement)

    # ════════════════════════════════════════════════════════════════════════
    # Proposal Management
    # ════════════════════════════════════════════════════════════════════════

    async def approve_proposal(
        self,
        proposal_id: UUID,
        actor_id: UUID,
        idempotency_key: str | None = None,
    ) -> Allocation:
        """Approve a proposal and create an allocation in PROPOSED state.
        
        Does NOT reserve stock. Stock is reserved only via reserve_allocation().
        """
        # Get the proposal
        stmt = select(ProposedAllocation).where(ProposedAllocation.id == proposal_id)
        result = await self.session.execute(stmt)
        proposal = result.scalar_one_or_none()

        if not proposal:
            raise ProposalNotFoundError(proposal_id)

        if proposal.status not in (
            ProposedAllocationStatus.PROPOSED,
            ProposedAllocationStatus.APPROVED,
        ):
            raise AllocationError(
                f"Proposal must be in PROPOSED or APPROVED state, current: {proposal.status.value}",
                "PROPOSAL_NOT_APPROVED",
                {"proposal_id": str(proposal_id), "status": proposal.status.value},
            )

        if proposal.status == ProposedAllocationStatus.PROPOSED:
            proposal.status = ProposedAllocationStatus.APPROVED

        # Check for existing allocation (idempotency / duplicate prevention)
        stmt = select(Allocation).where(Allocation.proposal_id == proposal_id)
        result = await self.session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            # Allocation already exists for this proposal - idempotent return
            return existing

        # Get run for organization_id and expiry
        # OptimizationRun imported at module level
        stmt = select(OptimizationRun).where(OptimizationRun.id == proposal.run_id)
        result = await self.session.execute(stmt)
        run = result.scalar_one_or_none()

        if not run:
            raise AllocationError(
                f"Optimization run {proposal.run_id} not found",
                "RUN_NOT_FOUND",
                {"run_id": str(proposal.run_id)},
            )

        # Create allocation in PROPOSED state
        allocation = Allocation(
            id=uuid4(),
            proposal_id=proposal.id,
            organization_id=run.organization_id,
            batch_id=proposal.batch_id,
            request_id=proposal.request_id,
            request_item_id=proposal.request_item_id,
            quantity=proposal.quantity,
            unit_of_measure=proposal.unit_of_measure,
            status=AllocationStatus.PROPOSED,
            expires_at=run.expires_at,
        )

        self.session.add(allocation)

        # Record initial status
        history = AllocationStatusHistory(
            allocation_id=allocation.id,
            from_status=None,
            to_status=AllocationStatus.PROPOSED,
            actor_id=actor_id,
            reason="Proposal approved",
            meta={"idempotency_key": idempotency_key} if idempotency_key else {},
        )
        self.session.add(history)

        await self.session.flush()
        return allocation

    async def reject_proposal(
        self,
        proposal_id: UUID,
        actor_id: UUID,
        reason: str,
        idempotency_key: str | None = None,
    ) -> None:
        """Reject a proposal with a required reason."""
        if not reason or not reason.strip():
            raise AllocationError(
                "Rejection reason is required",
                "REJECTION_REASON_REQUIRED",
            )

        stmt = select(ProposedAllocation).where(ProposedAllocation.id == proposal_id)
        result = await self.session.execute(stmt)
        proposal = result.scalar_one_or_none()

        if not proposal:
            raise ProposalNotFoundError(proposal_id)

        # Mark proposal as rejected
        proposal.status = ProposedAllocationStatus.REJECTED

        # If there's an existing allocation, mark it rejected
        stmt = select(Allocation).where(Allocation.proposal_id == proposal_id)
        result = await self.session.execute(stmt)
        allocation = result.scalar_one_or_none()

        if allocation:
            self._validate_transition(allocation, AllocationStatus.REJECTED)
            await self._record_status_change(
                allocation,
                AllocationStatus.REJECTED,
                actor_id,
                reason=reason,
                metadata={"idempotency_key": idempotency_key} if idempotency_key else {},
            )

        await self.session.commit()

    # ════════════════════════════════════════════════════════════════════════
    # Revalidation
    # ════════════════════════════════════════════════════════════════════════

    async def revalidate_allocation(
        self,
        allocation_id: UUID,
        actor_id: UUID,
    ) -> dict[str, Any]:
        """Revalidate an allocation before reservation.
        
        Checks:
        - Inventory batch exists, belongs to org, is eligible, not expired, has available qty
        - Request is still open and has outstanding quantity
        - Request item matches and has outstanding quantity
        - Actor has permission
        """
        stmt = select(Allocation).where(Allocation.id == allocation_id)
        result = await self.session.execute(stmt)
        allocation = result.scalar_one_or_none()

        if not allocation:
            raise AllocationNotFoundError(allocation_id)

        # Must be in APPROVED state for reservation
        if allocation.status != AllocationStatus.APPROVED:
            raise RevalidationError(
                f"Allocation must be APPROVED for revalidation, current: {allocation.status.value}",
                {"allocation_id": str(allocation_id), "status": allocation.status.value},
            )

        # Check actor permissions (via Rudra's auth)
        # In production, this would use the auth dependency
        # For now, we assume the actor is authorized if they can call this method

        # Use repository if available, otherwise direct query for testing
        if self._inventory_repo:
            batch = await self._inventory_repo.get_by_ids(allocation.organization_id, [allocation.batch_id])
            batch = batch[0] if batch else None
        else:
            from app.inventory.models import (
    InventoryBatch,
    InventoryBatchStatus,
)
            stmt = select(InventoryBatch).where(InventoryBatch.id == allocation.batch_id)
            result = await self.session.execute(stmt)
            batch = result.scalar_one_or_none()

        if not batch:
            raise RevalidationError(
                f"Inventory batch {allocation.batch_id} not found",
                {"batch_id": str(allocation.batch_id)},
            )

        # Validate batch organization
        if batch.organization_id != allocation.organization_id:
            raise RevalidationError(
                "Batch belongs to different organization",
                {"batch_org": str(batch.organization_id), "alloc_org": str(allocation.organization_id)},
            )

        # Validate batch eligibility
        if batch.status != "available":
            raise RevalidationError(
                f"Batch is not available for reservation, status: {batch.status}",
                {"batch_id": str(batch.id), "status": batch.status},
            )

        # Validate expiration
        if batch.expiration_date and batch.expiration_date < datetime.utcnow().date():
            raise RevalidationError(
                "Batch has expired",
                {"batch_id": str(batch.id), "expiration_date": batch.expiration_date.isoformat()},
            )

        # Validate available quantity
        available = batch.quantity_available
        if available < allocation.quantity:
            raise RevalidationError(
                f"Insufficient available quantity: {available} < {allocation.quantity}",
                {"available": available, "requested": allocation.quantity},
            )

        # Validate request
        if self._request_repo:
            request = await self._request_repo.get_by_id(allocation.organization_id, allocation.request_id)
        else:
            from app.requests.models import Request as ResourceRequest
            stmt = select(ResourceRequest).where(ResourceRequest.id == allocation.request_id)
            result = await self.session.execute(stmt)
            request = result.scalar_one_or_none()

        if not request:
            raise RevalidationError(
                f"Request {allocation.request_id} not found",
                {"request_id": str(allocation.request_id)},
            )

        if request.organization_id != allocation.organization_id:
            raise RevalidationError(
                "Request belongs to different organization",
            )

        if request.status not in ("open", "partially_fulfilled"):
            raise RevalidationError(
                f"Request is not open for fulfillment, status: {request.status}",
                {"request_id": str(request.id), "status": request.status},
            )

        # Validate request item
        if self._request_repo:
            items = await self._request_repo.get_items_for_requests([allocation.request_id])
            item = next((i for i in items if i.id == allocation.request_item_id), None)
        else:
            from app.requests.models import RequestItem
            stmt = select(RequestItem).where(RequestItem.id == allocation.request_item_id)
            result = await self.session.execute(stmt)
            item = result.scalar_one_or_none()

        if not item:
            raise RevalidationError(
                f"Request item {allocation.request_item_id} not found",
                {"item_id": str(allocation.request_item_id)},
            )

        if item.request_id != allocation.request_id:
            raise RevalidationError(
                "Request item does not belong to request",
            )

        # Check outstanding quantity on request item
        outstanding = item.quantity_requested - item.quantity_fulfilled
        if outstanding < allocation.quantity:
            raise RevalidationError(
                f"Request item has insufficient outstanding quantity: {outstanding} < {allocation.quantity}",
                {"outstanding": outstanding, "requested": allocation.quantity},
            )

        return {
            "valid": True,
            "batch": {
                "id": str(batch.id),
                "available": available,
                "status": batch.status,
            },
            "request": {
                "id": str(request.id),
                "status": request.status,
            },
            "item": {
                "id": str(item.id),
                "outstanding": outstanding,
            },
        }

    # ═════════════════════════════════════════════════════════════════════════
    # Transactional Reservation
    # ════════════════════════════════════════════════════════════════════════

    async def reserve_allocation(
        self,
        allocation_id: UUID,
        actor_id: UUID,
        idempotency_key: str | None = None,
    ) -> Allocation:
        """Reserve inventory for an approved allocation.
        
        Atomic transaction:
        1. Lock allocation row
        2. Verify status is APPROVED
        3. Lock inventory batch row (SELECT FOR UPDATE)
        4. Revalidate batch availability and eligibility
        5. Revalidate request outstanding quantity
        6. Decrease available, increase reserved on batch
        7. Create RESERVATION inventory movement
        8. Update allocation status to RESERVED with expiry
        9. Commit all together
        """
        import hashlib
        import json
        
        payload_hash = hashlib.sha256(json.dumps({"allocation_id": str(allocation_id), "actor_id": str(actor_id)}, sort_keys=True).encode()).hexdigest()[:16]
        
        # Check idempotency
        existing = await self._check_idempotency(idempotency_key, "reserve", payload_hash)
        if existing:
            # Return the existing allocation
            stmt = select(Allocation).where(Allocation.id == allocation_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        # Lock allocation row
        stmt = select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        result = await self.session.execute(stmt)
        allocation = result.scalar_one_or_none()

        if not allocation:
            raise AllocationNotFoundError(allocation_id)

        # Check for existing reservation (idempotency) - must be before state validation
        if allocation.status == AllocationStatus.RESERVED:
            # Already reserved - return existing (idempotent)
            return allocation

        # Validate state
        if allocation.status != AllocationStatus.APPROVED:
            raise ReservationError(
                f"Allocation must be APPROVED for reservation, current: {allocation.status.value}",
                {"allocation_id": str(allocation_id), "status": allocation.status.value},
            )

        # Lock batch row
        from app.inventory.models import (
    InventoryBatch,
    InventoryBatchStatus,
)
        stmt = select(InventoryBatch).where(InventoryBatch.id == allocation.batch_id).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise ReservationError(
                f"Inventory batch {allocation.batch_id} not found",
                {"batch_id": str(allocation.batch_id)},
            )

        # Revalidate batch
        if batch.organization_id != allocation.organization_id:
            raise ReservationError(
                "Batch belongs to different organization",
            )

        if batch.status != InventoryBatchStatus.AVAILABLE:
            raise ReservationError(
                f"Batch is not available, status: {batch.status}",
                {"status": batch.status},
            )

        if batch.expiration_date and batch.expiration_date < datetime.utcnow().date():
            raise ReservationError(
                "Batch has expired",
                {"expiration_date": batch.expiration_date.isoformat()},
            )

        # Check available quantity
        available = batch.quantity_available
        if available < allocation.quantity:
            raise ReservationError(
                f"Insufficient available quantity: {available} < {allocation.quantity}",
                {"available": available, "requested": allocation.quantity},
            )

        # Revalidate request item outstanding quantity
        from app.requests.models import RequestItem
        stmt = select(RequestItem).where(RequestItem.id == allocation.request_item_id).with_for_update()
        result = await self.session.execute(stmt)
        item = result.scalar_one_or_none()

        if not item:
            raise ReservationError(
                f"Request item {allocation.request_item_id} not found",
            )

        outstanding = item.quantity_requested - item.quantity_fulfilled
        if outstanding < allocation.quantity:
            raise ReservationError(
                f"Insufficient outstanding quantity on request item: {outstanding} < {allocation.quantity}",
                {"outstanding": outstanding, "requested": allocation.quantity},
            )

        # All validations passed - perform atomic reservation
        quantity_before_available = batch.quantity_available
        quantity_before_reserved = batch.quantity_reserved

        batch.quantity_available -= allocation.quantity
        batch.quantity_reserved += allocation.quantity

        # Create RESERVATION movement
        await self._create_movement(
            batch_id=batch.id,
            organization_id=allocation.organization_id,
            movement_type=MovementType.RESERVED,
            quantity=allocation.quantity,
            quantity_before=quantity_before_available,
            quantity_after=batch.quantity_available,
            reference_type="allocation",
            reference_id=allocation.id,
            actor_id=actor_id,
            notes=f"Reserved for allocation {allocation.id}",
        )

        # Record allocation status change
        history = AllocationStatusHistory(
            allocation_id=allocation.id,
            from_status=allocation.status,
            to_status=AllocationStatus.RESERVED,
            actor_id=actor_id,
            reason="Inventory reserved",
            meta={
                "idempotency_key": idempotency_key,
                "payload_hash": payload_hash,
                "batch_id": str(batch.id),
                "quantity": allocation.quantity,
                "quantity_before_available": quantity_before_available,
                "quantity_after_available": batch.quantity_available,
                "quantity_before_reserved": quantity_before_reserved,
                "quantity_after_reserved": batch.quantity_reserved,
            },
        )
        self.session.add(history)

        # Update allocation
        allocation.status = AllocationStatus.RESERVED
        allocation.reserved_at = datetime.utcnow()
        allocation.expires_at = datetime.utcnow() + timedelta(hours=72)  # 72-hour TTL
        allocation.updated_at = datetime.utcnow()

        await self.session.commit()
        return allocation

    # ═════════════════════════════════════════════════════════════════════════
    # Fulfillment (Pickup -> Transit -> Delivery)
    # ═════════════════════════════════════════════════════════════════════════

    async def pickup_allocation(
        self,
        allocation_id: UUID,
        actor_id: UUID,
        quantity: int,
        idempotency_key: str | None = None,
    ) -> Allocation:
        """Record pickup of reserved inventory by volunteer.
        
        Moves inventory from reserved -> in_transit.
        This is the first step of fulfillment (pickup by volunteer).
        """
        if quantity <= 0:
            raise FulfillmentError(
                "Pickup quantity must be positive",
                "INVALID_QUANTITY",
                {"quantity": quantity},
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({"allocation_id": str(allocation_id), "actor_id": str(actor_id), "quantity": quantity}, sort_keys=True).encode()).hexdigest()[:16]
        
        existing = await self._check_idempotency(idempotency_key, "pickup", payload_hash)
        if existing:
            stmt = select(Allocation).where(Allocation.id == allocation_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        # Lock allocation
        stmt = select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        result = await self.session.execute(stmt)
        allocation = result.scalar_one_or_none()

        if not allocation:
            raise AllocationNotFoundError(allocation_id)

        if allocation.status not in (AllocationStatus.RESERVED, AllocationStatus.PARTIALLY_FULFILLED):
            raise FulfillmentError(
                f"Allocation must be RESERVED or PARTIALLY_FULFILLED for pickup, current: {allocation.status.value}",
                "INVALID_STATE_FOR_PICKUP",
                {"status": allocation.status.value},
            )

        # Check remaining reserved quantity
        remaining = allocation.quantity - allocation.quantity_fulfilled
        if quantity > remaining:
            raise FulfillmentError(
                f"Cannot pickup {quantity}, only {remaining} remaining reserved",
                "QUANTITY_EXCEEDS_REMAINING",
                {"requested": quantity, "remaining": remaining, "total": allocation.quantity, "fulfilled": allocation.quantity_fulfilled},
            )

        # Lock batch
        from app.inventory.models import (
    InventoryBatch,
    InventoryBatchStatus,
)
        stmt = select(InventoryBatch).where(InventoryBatch.id == allocation.batch_id).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise FulfillmentError(
                f"Inventory batch {allocation.batch_id} not found",
                "BATCH_NOT_FOUND",
                {"batch_id": str(allocation.batch_id)},
            )

        # Move from reserved -> in_transit
        batch.quantity_reserved -= quantity
        batch.quantity_in_transit += quantity

        # Create PICKUP movement
        await self._create_movement(
            batch_id=batch.id,
            organization_id=allocation.organization_id,
            movement_type=MovementType.PICKUP,
            quantity=quantity,
            quantity_before=batch.quantity_reserved + quantity,
            quantity_after=batch.quantity_reserved,
            reference_type="allocation",
            reference_id=allocation.id,
            actor_id=actor_id,
            notes=f"Picked up for allocation {allocation.id}",
        )

        # Update allocation
        new_status = AllocationStatus.PARTIALLY_FULFILLED if allocation.quantity_fulfilled + quantity < allocation.quantity else AllocationStatus.FULFILLED
        if allocation.status != new_status:
            self._validate_transition(allocation, new_status)
            await self._record_status_change(
                allocation,
                new_status,
                actor_id,
                reason=f"Picked up {quantity} units",
                meta={
                    "idempotency_key": idempotency_key,
                    "payload_hash": payload_hash,
                    "quantity": quantity,
                    "total_fulfilled": allocation.quantity_fulfilled,
                },
            )
        else:
            allocation.updated_at = datetime.utcnow()

        # Update batch timestamps
        batch.updated_at = datetime.utcnow()

        await self.session.commit()
        return allocation

    async def deliver_allocation(
        self,
        allocation_id: UUID,
        actor_id: UUID,
        quantity: int,
        idempotency_key: str | None = None,
    ) -> Allocation:
        """Record delivery of in-transit inventory to recipient.
        
        Moves inventory from in_transit -> delivered.
        This is the second step of fulfillment (delivery confirmation).
        """
        if quantity <= 0:
            raise FulfillmentError(
                "Delivery quantity must be positive",
                "INVALID_QUANTITY",
                {"quantity": quantity},
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({"allocation_id": str(allocation_id), "actor_id": str(actor_id), "quantity": quantity}, sort_keys=True).encode()).hexdigest()[:16]
        
        existing = await self._check_idempotency(idempotency_key, "deliver", payload_hash)
        if existing:
            stmt = select(Allocation).where(Allocation.id == allocation_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        # Lock allocation
        stmt = select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        result = await self.session.execute(stmt)
        allocation = result.scalar_one_or_none()

        if not allocation:
            raise AllocationNotFoundError(allocation_id)

        if allocation.status not in (AllocationStatus.PARTIALLY_FULFILLED, AllocationStatus.FULFILLED):
            raise FulfillmentError(
                f"Allocation must be PARTIALLY_FULFILLED or FULFILLED for delivery, current: {allocation.status.value}",
                "INVALID_STATE_FOR_DELIVERY",
                {"status": allocation.status.value},
            )

        # Lock batch
        from app.inventory.models import (
            InventoryBatch,
            InventoryBatchStatus,
        )
        stmt = select(InventoryBatch).where(InventoryBatch.id == allocation.batch_id).with_for_update()
        result = await self.session.execute(stmt)
        batch = result.scalar_one_or_none()

        if not batch:
            raise FulfillmentError(
                f"Inventory batch {allocation.batch_id} not found",
                "BATCH_NOT_FOUND",
                {"batch_id": str(allocation.batch_id)},
            )

        # Check in-transit quantity available on the batch and remaining on this allocation
        remaining_for_allocation = allocation.quantity - allocation.quantity_fulfilled
        in_transit = min(batch.quantity_in_transit, remaining_for_allocation)
        if quantity > in_transit:
            raise FulfillmentError(
                f"Cannot deliver {quantity}, only {in_transit} in transit",
                "QUANTITY_EXCEEDS_IN_TRANSIT",
                {
                    "requested": quantity,
                    "in_transit": in_transit,
                    "batch_in_transit": batch.quantity_in_transit,
                    "allocation_remaining": remaining_for_allocation,
                },
            )

        # Move from in_transit -> delivered (quantity_total tracks on-hand: avail + reserved + in_transit)
        batch.quantity_in_transit -= quantity
        batch.quantity_total -= quantity
        batch.quantity_delivered += quantity

        # Create DELIVERY movement
        await self._create_movement(
            batch_id=batch.id,
            organization_id=allocation.organization_id,
            movement_type=MovementType.DELIVERY,
            quantity=quantity,
            quantity_before=batch.quantity_in_transit + quantity,
            quantity_after=batch.quantity_in_transit,
            reference_type="allocation",
            reference_id=allocation.id,
            actor_id=actor_id,
            notes=f"Delivered for allocation {allocation.id}",
        )

        # Update allocation fulfilled quantity
        allocation.quantity_fulfilled += quantity
        if allocation.quantity_fulfilled >= allocation.quantity and allocation.fulfilled_at is None:
            allocation.fulfilled_at = datetime.utcnow()
        new_status = AllocationStatus.FULFILLED if allocation.quantity_fulfilled >= allocation.quantity else AllocationStatus.PARTIALLY_FULFILLED
        
        if new_status != allocation.status:
            self._validate_transition(allocation, new_status)
            await self._record_status_change(
                allocation,
                new_status,
                actor_id,
                reason=f"Delivered {quantity} units",
                meta={
                    "idempotency_key": idempotency_key,
                    "payload_hash": payload_hash,
                    "quantity": quantity,
                    "total_fulfilled": allocation.quantity_fulfilled,
                },
            )
        else:
            allocation.updated_at = datetime.utcnow()

        # Update request item and parent request fulfillment status
        from app.requests.models import Request, RequestItem, RequestStatus
        stmt = select(RequestItem).where(RequestItem.id == allocation.request_item_id).with_for_update()
        result = await self.session.execute(stmt)
        item = result.scalar_one_or_none()
        
        if item:
            item.quantity_fulfilled += quantity
            item.is_fulfilled = item.quantity_fulfilled >= item.quantity_requested
            item.updated_at = datetime.utcnow()

            req_stmt = select(Request).where(Request.id == item.request_id).with_for_update()
            req_result = await self.session.execute(req_stmt)
            parent_request = req_result.scalar_one_or_none()
            if parent_request:
                all_items_stmt = select(RequestItem).where(RequestItem.request_id == parent_request.id)
                all_items = list((await self.session.execute(all_items_stmt)).scalars().all())
                if all_items and all(i.is_fulfilled for i in all_items):
                    parent_request.status = RequestStatus.FULFILLED
                elif any(i.quantity_fulfilled > 0 for i in all_items):
                    parent_request.status = RequestStatus.PARTIALLY_FULFILLED
                parent_request.updated_at = datetime.utcnow()

        # Update batch timestamps
        batch.updated_at = datetime.utcnow()

        await self.session.commit()
        return allocation

    # ═════════════════════════════════════════════════════════════════════════
    # Cancellation
    # ═════════════════════════════════════════════════════════════════════════

    async def cancel_allocation(
        self,
        allocation_id: UUID,
        actor_id: UUID,
        reason: str,
        idempotency_key: str | None = None,
    ) -> Allocation:
        """Cancel an allocation with proper inventory release.
        
        Behavior by state:
        - PROPOSED, APPROVED: Cancel without inventory changes
        - RESERVED: Release reserved quantity back to available
        - PARTIALLY_FULFILLED: Release only unfulfilled reserved quantity
        - FULFILLED: Rejected (cannot cancel delivered goods - requires return workflow)
        - Terminal states (REJECTED, CANCELLED, EXPIRED, STALE): Rejected
        """
        if not reason or not reason.strip():
            raise CancellationError(
                "Cancellation reason is required",
                "CANCELLATION_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({"allocation_id": str(allocation_id), "actor_id": str(actor_id), "reason": reason}, sort_keys=True).encode()).hexdigest()[:16]
        
        existing = await self._check_idempotency(idempotency_key, "cancel", payload_hash)
        if existing:
            stmt = select(Allocation).where(Allocation.id == allocation_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        # Lock allocation
        stmt = select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        result = await self.session.execute(stmt)
        allocation = result.scalar_one_or_none()

        if not allocation:
            raise AllocationNotFoundError(allocation_id)

        # Check if already cancelled (idempotent)
        if allocation.status == AllocationStatus.CANCELLED:
            return allocation

        # Validate transition
        self._validate_transition(allocation, AllocationStatus.CANCELLED)

        released_quantity = 0

        if allocation.status in (AllocationStatus.RESERVED, AllocationStatus.PARTIALLY_FULFILLED):
            # Need to release reserved but unfulfilled quantity
            reserved_unfulfilled = allocation.quantity - allocation.quantity_fulfilled

            if reserved_unfulfilled > 0:
                # Lock batch
                from app.inventory.models import (
    InventoryBatch,
    InventoryBatchStatus,
)
                stmt = select(InventoryBatch).where(InventoryBatch.id == allocation.batch_id).with_for_update()
                result = await self.session.execute(stmt)
                batch = result.scalar_one_or_none()

                if not batch:
                    raise CancellationError(
                        f"Inventory batch {allocation.batch_id} not found",
                        "BATCH_NOT_FOUND",
                        {"batch_id": str(allocation.batch_id)},
                    )

                # Release: reserved -> available
                batch.quantity_reserved -= reserved_unfulfilled
                batch.quantity_available += reserved_unfulfilled
                batch.updated_at = datetime.utcnow()

                # Create RESERVATION_RELEASE movement
                await self._create_movement(
                    batch_id=batch.id,
                    organization_id=allocation.organization_id,
                    movement_type=MovementType.RESERVATION_RELEASED,
                    quantity=reserved_unfulfilled,
                    quantity_before=batch.quantity_reserved + reserved_unfulfilled,
                    quantity_after=batch.quantity_reserved,
                    reference_type="allocation",
                    reference_id=allocation.id,
                    actor_id=actor_id,
                    notes=f"Released reservation for cancelled allocation {allocation.id}",
                )

                released_quantity = reserved_unfulfilled

        # Record status change
        await self._record_status_change(
            allocation,
            AllocationStatus.CANCELLED,
            actor_id,
            reason=reason,
            meta={
                "idempotency_key": idempotency_key,
                "payload_hash": payload_hash,
                "released_quantity": released_quantity,
            },
        )

        await self.session.commit()
        return allocation

    # ═════════════════════════════════════════════════════════════════════════
    # Expiration Processing
    # ═════════════════════════════════════════════════════════════════════════

    async def expire_reservations(self, actor_id: UUID | None = None) -> int:
        """Expire reservations that have passed their TTL.
        
        Called by scheduled job. Processes all expired RESERVED allocations.
        
        For each:
        1. Lock allocation row
        2. Recheck status and expiry (may have been fulfilled/cancelled)
        3. If still RESERVED and expired, release reserved quantity
        4. Create expiration movement
        5. Update status to EXPIRED
        
        Returns count of expired allocations.
        """
        now = datetime.utcnow()

        # Find candidates - use FOR UPDATE SKIP LOCKED to allow parallel processing
        stmt = select(Allocation).where(
            Allocation.status == AllocationStatus.RESERVED,
            Allocation.expires_at < now,
        ).with_for_update(skip_locked=True)

        result = await self.session.execute(stmt)
        allocations = result.scalars().all()

        count = 0
        for allocation in allocations:
            # Recheck after acquiring lock
            if allocation.status != AllocationStatus.RESERVED:
                continue
            if allocation.expires_at and allocation.expires_at >= now:
                continue

            # Release reserved quantity
            reserved_unfulfilled = allocation.quantity - allocation.quantity_fulfilled

            if reserved_unfulfilled > 0:
                # Lock batch
                from app.inventory.models import (
    InventoryBatch,
    InventoryBatchStatus,
)
                stmt = select(InventoryBatch).where(InventoryBatch.id == allocation.batch_id).with_for_update()
                result = await self.session.execute(stmt)
                batch = result.scalar_one_or_none()

                if batch:
                    batch.quantity_reserved -= reserved_unfulfilled
                    batch.quantity_available += reserved_unfulfilled
                    batch.updated_at = datetime.utcnow()

                    # Create EXPIRATION movement
                    await self._create_movement(
                        batch_id=batch.id,
                        organization_id=allocation.organization_id,
                        movement_type=MovementType.EXPIRATION,
                        quantity=reserved_unfulfilled,
                        quantity_before=batch.quantity_reserved + reserved_unfulfilled,
                        quantity_after=batch.quantity_reserved,
                        reference_type="allocation",
                        reference_id=allocation.id,
                        actor_id=actor_id or UUID(int=0),
                        notes=f"Expired reservation for allocation {allocation.id}",
                    )

            # Record expiration
            await self._record_status_change(
                allocation,
                AllocationStatus.EXPIRED,
                actor_id or UUID(int=0),  # System actor if none provided
                reason="Reservation expired (TTL exceeded)",
                meta={
                    "expired_at": now.isoformat(),
                    "released_quantity": reserved_unfulfilled,
                },
            )

            count += 1

        if count > 0:
            await self.session.commit()

        return count

    async def mark_stale_proposals(self, actor_id: UUID | None = None) -> int:
        """Mark stale proposals. Called by scheduled job."""
        now = datetime.utcnow()
        stmt = select(Allocation).where(
            Allocation.status == AllocationStatus.PROPOSED,
            Allocation.expires_at < now,
        ).with_for_update(skip_locked=True)

        result = await self.session.execute(stmt)
        allocations = result.scalars().all()

        count = 0
        for allocation in allocations:
            # Recheck after lock
            if allocation.status != AllocationStatus.PROPOSED:
                continue
            if allocation.expires_at and allocation.expires_at >= now:
                continue

            await self._record_status_change(
                allocation,
                AllocationStatus.STALE,
                actor_id or UUID(int=0),
                reason="Proposal expired without action",
                meta={"expired_at": allocation.expires_at.isoformat() if allocation.expires_at else None},
            )
            count += 1

        if count > 0:
            await self.session.commit()

        return count

    # ═════════════════════════════════════════════════════════════════════════
    # Approval / Rejection of Allocations (not proposals)
    # ═════════════════════════════════════════════════════════════════════════

    async def approve_allocation(
        self,
        allocation_id: UUID,
        actor_id: UUID,
        idempotency_key: str | None = None,
    ) -> Allocation:
        """Approve an allocation (PROPOSED -> APPROVED).
        
        This is a separate step from proposal approval.
        Proposal approval creates the allocation in PROPOSED state.
        This approval moves it to APPROVED, ready for reservation.
        """
        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({"allocation_id": str(allocation_id), "actor_id": str(actor_id)}, sort_keys=True).encode()).hexdigest()[:16]
        
        existing = await self._check_idempotency(idempotency_key, "approve_allocation", payload_hash)
        if existing:
            stmt = select(Allocation).where(Allocation.id == allocation_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        result = await self.session.execute(stmt)
        allocation = result.scalar_one_or_none()

        if not allocation:
            raise AllocationNotFoundError(allocation_id)

        if allocation.status != AllocationStatus.PROPOSED:
            raise AllocationError(
                f"Allocation must be PROPOSED for approval, current: {allocation.status.value}",
                "INVALID_STATE_FOR_APPROVAL",
                {"status": allocation.status.value},
            )

        # Idempotency: if already APPROVED, return
        if allocation.status == AllocationStatus.APPROVED:
            return allocation

        await self._record_status_change(
            allocation,
            AllocationStatus.APPROVED,
            actor_id,
            reason="Allocation approved for reservation",
            meta={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
        )

        await self.session.commit()
        return allocation

    async def reject_allocation(
        self,
        allocation_id: UUID,
        actor_id: UUID,
        reason: str,
        idempotency_key: str | None = None,
    ) -> Allocation:
        """Reject an allocation (PROPOSED/APPROVED -> REJECTED)."""
        if not reason or not reason.strip():
            raise AllocationError(
                "Rejection reason is required",
                "REJECTION_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({"allocation_id": str(allocation_id), "actor_id": str(actor_id), "reason": reason}, sort_keys=True).encode()).hexdigest()[:16]
        
        existing = await self._check_idempotency(idempotency_key, "reject_allocation", payload_hash)
        if existing:
            stmt = select(Allocation).where(Allocation.id == allocation_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        result = await self.session.execute(stmt)
        allocation = result.scalar_one_or_none()

        if not allocation:
            raise AllocationNotFoundError(allocation_id)

        if allocation.status not in (AllocationStatus.PROPOSED, AllocationStatus.APPROVED):
            raise AllocationError(
                f"Allocation must be PROPOSED or APPROVED for rejection, current: {allocation.status.value}",
                "INVALID_STATE_FOR_REJECTION",
                {"status": allocation.status.value},
            )

        # Idempotency
        if allocation.status == AllocationStatus.REJECTED:
            return allocation

        await self._record_status_change(
            allocation,
            AllocationStatus.REJECTED,
            actor_id,
            reason=reason,
            meta={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
        )

        await self.session.commit()
        return allocation

    # ═════════════════════════════════════════════════════════════════════════
    # Queries
    # ═════════════════════════════════════════════════════════════════════════

    async def get_allocation(self, allocation_id: UUID) -> Allocation | None:
        """Get allocation by ID."""
        stmt = select(Allocation).where(Allocation.id == allocation_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_proposal(self, proposal_id: UUID) -> ProposedAllocation | None:
        """Get proposal by ID."""
        stmt = select(ProposedAllocation).where(ProposedAllocation.id == proposal_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_allocation_history(self, allocation_id: UUID) -> list[AllocationStatusHistory]:
        """Get status history for an allocation."""
        stmt = select(AllocationStatusHistory).where(
            AllocationStatusHistory.allocation_id == allocation_id
        ).order_by(AllocationStatusHistory.created_at)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_allocations(
        self,
        organization_id: UUID,
        *,
        status: AllocationStatus | None = None,
        batch_id: UUID | None = None,
        request_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Allocation], int]:
        """List allocations with pagination."""
        from sqlalchemy import func as sql_func
        
        stmt = select(Allocation).where(Allocation.organization_id == organization_id)
        count_stmt = select(sql_func.count()).where(Allocation.organization_id == organization_id)
        
        if status:
            stmt = stmt.where(Allocation.status == status)
            count_stmt = count_stmt.where(Allocation.status == status)
        
        if batch_id:
            stmt = stmt.where(Allocation.batch_id == batch_id)
            count_stmt = count_stmt.where(Allocation.batch_id == batch_id)
        
        if request_id:
            stmt = stmt.where(Allocation.request_id == request_id)
            count_stmt = count_stmt.where(Allocation.request_id == request_id)
        
        stmt = stmt.order_by(Allocation.created_at.desc()).limit(limit).offset(offset)
        
        result = await self.session.execute(stmt)
        allocations = list(result.scalars().all())
        
        count_result = await self.session.execute(count_stmt)
        total = count_result.scalar_one()
        
        return allocations, total

    async def get_proposal_allocation(self, proposal_id: UUID) -> Allocation | None:
        """Get allocation created from a proposal."""
        stmt = select(Allocation).where(Allocation.proposal_id == proposal_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()