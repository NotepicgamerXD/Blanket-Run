"""Delivery service - task management, assignment, pickup, delivery, and returns."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.allocations.models import Allocation, AllocationStatus
from app.allocations.service import AllocationService
from app.deliveries.models import (
    DeliveryStatus,
    DeliveryStatusHistory,
    DeliveryTask,
    is_valid_delivery_transition,
)
from app.optimization.interfaces import OptimizationError
from app.shared.contracts import (
    InventoryBatchProtocol,
    InventoryBatchRepository,
    InventoryMovementRepository,
    MembershipRepository,
    MovementType,
    RequestItemProtocol,
    RequestRepository,
)
from app.volunteers.service import VolunteerService


class DeliveryError(OptimizationError):
    """Base delivery error."""

    def __init__(self, message: str, code: str = "DELIVERY_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message, code, details)


class DeliveryTaskNotFoundError(DeliveryError):
    """Delivery task not found."""

    def __init__(self, task_id: UUID):
        super().__init__(
            f"Delivery task {task_id} not found",
            "DELIVERY_TASK_NOT_FOUND",
            {"task_id": str(task_id)},
        )


class InvalidDeliveryTransitionError(DeliveryError):
    """Invalid state transition attempted."""

    def __init__(self, from_status: str, to_status: str):
        super().__init__(
            f"Invalid transition from {from_status} to {to_status}",
            "INVALID_DELIVERY_TRANSITION",
            {"from_status": from_status, "to_status": to_status},
        )


class VolunteerNotEligibleError(DeliveryError):
    """Volunteer not eligible for this delivery."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, "VOLUNTEER_NOT_ELIGIBLE", details)


class IdempotencyConflictError(DeliveryError):
    """Idempotency key conflict - same key, different request."""

    def __init__(self, key: str):
        super().__init__(
            f"Idempotency key {key} already used with different request",
            "IDEMPOTENCY_CONFLICT",
            {"idempotency_key": key},
        )


class QuantityExceedsError(DeliveryError):
    """Quantity exceeds available/in-transit quantity."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, "QUANTITY_EXCEEDS", details)


class AllocationNotReadyError(DeliveryError):
    """Allocation not in RESERVED state."""

    def __init__(self, allocation_id: UUID, current_status: str):
        super().__init__(
            f"Allocation {allocation_id} is not RESERVED (current: {current_status})",
            "ALLOCATION_NOT_READY",
            {"allocation_id": str(allocation_id), "status": current_status},
        )


class DeliveryService:
    """Service for managing delivery tasks and lifecycle."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        inventory_repo: InventoryBatchRepository | None = None,
        request_repo: RequestRepository | None = None,
        movement_repo: InventoryMovementRepository | None = None,
        membership_repo: MembershipRepository | None = None,
    ):
        self.session = session
        self._inventory_repo = inventory_repo
        self._request_repo = request_repo
        self._movement_repo = movement_repo
        self._membership_repo = membership_repo

        # Initialize sub-services
        self._allocation_service = AllocationService(
            session=session,
            inventory_repo=inventory_repo,
            request_repo=request_repo,
            movement_repo=movement_repo,
        )
        self._volunteer_service = VolunteerService(
            session=session,
            membership_repo=membership_repo,
        )

    # ════════════════════════════════════════════════════════════════════════
    # Helpers
    # ═══════════════════════════════════════════════════════════════════════

    def _validate_transition(self, task: DeliveryTask, new_status: DeliveryStatus) -> None:
        """Validate that a status transition is legal."""
        if not is_valid_delivery_transition(task.status, new_status):
            raise InvalidDeliveryTransitionError(task.status.value, new_status.value)

    async def _record_status_change(
        self,
        task: DeliveryTask,
        new_status: DeliveryStatus,
        actor_id: UUID,
        reason: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Record a status change in history."""
        history = DeliveryStatusHistory(
            delivery_task_id=task.id,
            from_status=task.status,
            to_status=new_status,
            actor_id=actor_id,
            reason=reason,
            meta=metadata or {},
        )
        self.session.add(history)
        task.status = new_status
        task.updated_at = datetime.utcnow()
        task.last_updated_by = actor_id

    async def _check_idempotency(
        self,
        idempotency_key: str,
        operation_type: str,
        expected_payload_hash: str,
    ) -> DeliveryStatusHistory | None:
        """Check if idempotency key exists and matches the request."""
        if not idempotency_key:
            return None

        stmt = select(DeliveryStatusHistory).where(
            DeliveryStatusHistory.meta.contains({"idempotency_key": idempotency_key})
        ).order_by(DeliveryStatusHistory.created_at.desc()).limit(1)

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
        from app.optimization.persistence.models import InventoryMovement
        
        movement = InventoryMovement(
            id=UUID(bytes=__import__("uuid").uuid4().bytes),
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
    # Delivery Task Creation
    # ═══════════════════════════════════════════════════════════════════════

    async def create_delivery_task(
        self,
        organization_id: UUID,
        actor_id: UUID,
        allocation_id: UUID,
        quantity: int,
        unit_of_measure: str,
        pickup_location: str | None = None,
        pickup_latitude: float | None = None,
        pickup_longitude: float | None = None,
        pickup_instructions: str | None = None,
        pickup_contact_name: str | None = None,
        pickup_contact_phone: str | None = None,
        delivery_address: str = "",
        delivery_latitude: float | None = None,
        delivery_longitude: float | None = None,
        delivery_instructions: str | None = None,
        delivery_contact_name: str | None = None,
        delivery_contact_phone: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> DeliveryTask:
        """Create a delivery task from an allocation."""
        # Verify allocation exists and is in RESERVED state
        allocation = await self._allocation_service.get_allocation(allocation_id)
        if not allocation:
            raise AllocationNotReadyError(allocation_id, "not_found")

        if allocation.status != AllocationStatus.RESERVED:
            raise AllocationNotReadyError(allocation_id, allocation.status.value)

        if allocation.organization_id != organization_id:
            raise DeliveryError(
                "Allocation belongs to different organization",
                "ORG_MISMATCH",
                {"allocation_org": str(allocation.organization_id), "request_org": str(organization_id)},
            )

        if quantity > allocation.quantity - allocation.quantity_fulfilled:
            raise DeliveryError(
                f"Delivery quantity {quantity} exceeds remaining reserved quantity",
                "QUANTITY_EXCEEDS_RESERVED",
                {"requested": quantity, "available": allocation.quantity - allocation.quantity_fulfilled},
            )

        # Get allocation details for request info
        from app.optimization.persistence.models import RequestItem
        stmt = select(RequestItem).where(RequestItem.id == allocation.request_item_id)
        result = await self.session.execute(stmt)
        item = result.scalar_one_or_none()

        if not item:
            raise DeliveryError(
                f"Request item {allocation.request_item_id} not found",
                "ITEM_NOT_FOUND",
                {"item_id": str(allocation.request_item_id)},
            )

        # Create delivery task
        task = DeliveryTask(
            id=UUID(bytes=__import__("uuid").uuid4().bytes),
            organization_id=organization_id,
            allocation_id=allocation_id,
            request_id=allocation.request_id,
            request_item_id=allocation.request_item_id,
            quantity=quantity,
            unit_of_measure=unit_of_measure,
            pickup_location=pickup_location,
            pickup_latitude=pickup_latitude,
            pickup_longitude=pickup_longitude,
            pickup_instructions=pickup_instructions,
            pickup_contact_name=pickup_contact_name,
            pickup_contact_phone=pickup_contact_phone,
            delivery_address=delivery_address,
            delivery_latitude=delivery_latitude,
            delivery_longitude=delivery_longitude,
            delivery_instructions=delivery_instructions,
            delivery_contact_name=delivery_contact_name,
            delivery_contact_phone=delivery_contact_phone,
            status=DeliveryStatus.CREATED,
            created_by=actor_id,
            meta=meta or {},
        )

        self.session.add(task)
        await self.session.flush()
        return task

    # ════════════════════════════════════════════════════════════════════════
    # Assignment
    # ═══════════════════════════════════════════════════════════════════════

    async def assign_volunteer(
        self,
        task_id: UUID,
        actor_id: UUID,
        volunteer_id: UUID,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Assign a volunteer to a delivery task."""
        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "volunteer_id": str(volunteer_id)
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "assign", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status != DeliveryStatus.CREATED:
            raise DeliveryError(
                f"Task must be CREATED for assignment, current: {task.status.value}",
                "INVALID_STATE_FOR_ASSIGNMENT",
                {"status": task.status.value},
            )

        # Verify volunteer eligibility
        volunteer = await self._volunteer_service.get_volunteer(volunteer_id)
        if not volunteer:
            raise VolunteerNotEligibleError(f"Volunteer {volunteer_id} not found")

        if volunteer.organization_id != task.organization_id:
            raise VolunteerNotEligibleError(
                f"Volunteer belongs to different organization",
                {"volunteer_org": str(volunteer.organization_id), "task_org": str(task.organization_id)},
            )

        eligibility = await self._volunteer_service.check_eligibility(
            volunteer_id,
            task_quantity=task.quantity,
            delivery_distance_km=None,  # Could compute from lat/long
        )

        if not eligibility["eligible"]:
            raise VolunteerNotEligibleError(
                f"Volunteer not eligible: {', '.join(eligibility['issues'])}",
                {"issues": eligibility["issues"]},
            )

        # Assign
        task.assigned_volunteer_id = volunteer_id
        task.assigned_at = datetime.utcnow()
        task.assigned_by = actor_id

        await self._record_status_change(
            task,
            DeliveryStatus.ASSIGNED,
            actor_id,
            reason=f"Assigned to volunteer {volunteer_id}",
            metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
        )

        await self.session.commit()
        return task

    async def volunteer_accept_reject(
        self,
        task_id: UUID,
        actor_id: UUID,
        volunteer_id: UUID,
        accept: bool,
        reason: str | None = None,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Volunteer accepts or rejects an assigned task."""
        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "volunteer_id": str(volunteer_id), "accept": accept
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "accept_reject", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.assigned_volunteer_id != volunteer_id:
            raise DeliveryError(
                "Task is not assigned to this volunteer",
                "VOLUNTEER_MISMATCH",
                {"assigned_volunteer": str(task.assigned_volunteer_id), "request_volunteer": str(volunteer_id)},
            )

        if task.status != DeliveryStatus.ASSIGNED:
            raise DeliveryError(
                f"Task must be ASSIGNED for acceptance/rejection, current: {task.status.value}",
                "INVALID_STATE_FOR_ACCEPT_REJECT",
                {"status": task.status.value},
            )

        if accept:
            # Verify volunteer is still eligible
            volunteer = await self._volunteer_service.get_volunteer(volunteer_id)
            if not volunteer:
                raise VolunteerNotEligibleError(f"Volunteer {volunteer_id} not found")

            eligibility = await self._volunteer_service.check_eligibility(
                volunteer_id,
                task_quantity=task.quantity,
            )

            if not eligibility["eligible"]:
                raise VolunteerNotEligibleError(
                    f"Volunteer no longer eligible: {', '.join(eligibility['issues'])}",
                    {"issues": eligibility["issues"]},
                )

            await self._record_status_change(
                task,
                DeliveryStatus.ACCEPTED,
                actor_id,
                reason="Volunteer accepted assignment",
                metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
            )

            task.accepted_at = datetime.utcnow()
        else:
            if not reason or not reason.strip():
                raise DeliveryError(
                    "Rejection reason is required",
                    "REJECTION_REASON_REQUIRED",
                )

            await self._record_status_change(
                task,
                DeliveryStatus.ASSIGNMENT_REJECTED,
                actor_id,
                reason=reason,
                metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
            )

        await self.session.commit()
        return task

    # ════════════════════════════════════════════════════════════════════════
    # Pickup
    # ═══════════════════════════════════════════════════════════════════════

    async def confirm_pickup(
        self,
        task_id: UUID,
        actor_id: UUID,
        quantity: int,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Confirm pickup of inventory (reserved -> in_transit)."""
        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "quantity": quantity
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "pickup", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status not in (DeliveryStatus.ACCEPTED, DeliveryStatus.PICKUP_READY):
            raise DeliveryError(
                f"Task must be ACCEPTED or PICKUP_READY for pickup, current: {task.status.value}",
                "INVALID_STATE_FOR_PICKUP",
                {"status": task.status.value},
            )

        if quantity <= 0:
            raise DeliveryError(
                "Pickup quantity must be positive",
                "INVALID_QUANTITY",
                {"quantity": quantity},
            )

        if quantity > task.quantity - task.quantity_picked_up:
            raise QuantityExceedsError(
                f"Cannot pickup {quantity}, only {task.quantity - task.quantity_picked_up} remaining",
                {"requested": quantity, "available": task.quantity - task.quantity_picked_up},
            )

        # Lock allocation and verify it's still RESERVED
        allocation = await self._allocation_service.get_allocation(task.allocation_id)
        if not allocation:
            raise AllocationNotReadyError(task.allocation_id, "not_found")

        if allocation.status != AllocationStatus.RESERVED:
            raise AllocationNotReadyError(task.allocation_id, allocation.status.value)

        # Perform pickup via allocation service (moves reserved -> in_transit)
        await self._allocation_service.pickup_allocation(
            allocation_id=allocation.id,
            actor_id=actor_id,
            quantity=quantity,
            idempotency_key=idempotency_key,
        )

        # Update task
        task.quantity_picked_up += quantity
        task.picked_up_at = datetime.utcnow()

        if task.status == DeliveryStatus.PICKUP_READY:
            await self._record_status_change(
                task,
                DeliveryStatus.PICKED_UP,
                actor_id,
                reason=f"Picked up {quantity} units",
                metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
            )
        else:
            await self._record_status_change(
                task,
                DeliveryStatus.PICKED_UP,
                actor_id,
                reason=f"Picked up {quantity} units",
                metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
            )

        # If all picked up, move to IN_TRANSIT
        if task.quantity_picked_up >= task.quantity:
            await self._record_status_change(
                task,
                DeliveryStatus.IN_TRANSIT,
                actor_id,
                reason="All items picked up, in transit",
                metadata={},
            )
            task.in_transit_at = datetime.utcnow()
        else:
            # Partial pickup - stay in PICKED_UP (which is a sub-state)
            pass

        task.last_updated_by = actor_id
        await self.session.commit()
        return task

    # ════════════════════════════════════════════════════════════════════════
    # Delivery
    # ════════════════════════════════════════════════════════════════════════

    async def confirm_delivery(
        self,
        task_id: UUID,
        actor_id: UUID,
        quantity: int,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Confirm delivery of inventory (in_transit -> delivered)."""
        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "quantity": quantity
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "deliver", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status not in (DeliveryStatus.PICKED_UP, DeliveryStatus.IN_TRANSIT, DeliveryStatus.PARTIALLY_DELIVERED):
            raise DeliveryError(
                f"Task must be PICKED_UP, IN_TRANSIT, or PARTIALLY_DELIVERED for delivery, current: {task.status.value}",
                "INVALID_STATE_FOR_DELIVERY",
                {"status": task.status.value},
            )

        if quantity <= 0:
            raise DeliveryError(
                "Delivery quantity must be positive",
                "INVALID_QUANTITY",
                {"quantity": quantity},
            )

        if quantity > task.quantity_picked_up - task.quantity_delivered:
            raise QuantityExceedsError(
                f"Cannot deliver {quantity}, only {task.quantity_picked_up - task.quantity_delivered} in transit",
                {"requested": quantity, "in_transit": task.quantity_picked_up - task.quantity_delivered},
            )

        # Perform delivery via allocation service (moves in_transit -> delivered)
        await self._allocation_service.deliver_allocation(
            allocation_id=task.allocation_id,
            actor_id=actor_id,
            quantity=quantity,
            idempotency_key=idempotency_key,
        )

        # Update task
        task.quantity_delivered += quantity
        task.delivered_at = datetime.utcnow()
        task.last_updated_by = actor_id

        if task.quantity_delivered >= task.quantity:
            await self._record_status_change(
                task,
                DeliveryStatus.DELIVERED,
                actor_id,
                reason=f"Delivered {quantity} units (complete)",
                metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
            )
        else:
            await self._record_status_change(
                task,
                DeliveryStatus.PARTIALLY_DELIVERED,
                actor_id,
                reason=f"Delivered {quantity} units (partial)",
                metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
            )

        await self.session.commit()
        return task

    # ════════════════════════════════════════════════════════════════════════
    # Failure and Discrepancy
    # ════════════════════════════════════════════════════════════════════════

    async def report_failure(
        self,
        task_id: UUID,
        actor_id: UUID,
        reason: str,
        quantity_failed: int,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Report a delivery failure."""
        if not reason or not reason.strip():
            raise DeliveryError(
                "Failure reason is required",
                "FAILURE_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "reason": reason, "quantity_failed": quantity_failed
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "fail", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status not in (DeliveryStatus.PICKED_UP, DeliveryStatus.IN_TRANSIT, DeliveryStatus.PARTIALLY_DELIVERED):
            raise DeliveryError(
                f"Task must be in transit for failure report, current: {task.status.value}",
                "INVALID_STATE_FOR_FAILURE",
                {"status": task.status.value},
            )

        if quantity_failed < 0:
            raise DeliveryError(
                "Failed quantity cannot be negative",
                "INVALID_QUANTITY",
                {"quantity_failed": quantity_failed},
            )

        in_transit = task.quantity_picked_up - task.quantity_delivered
        if quantity_failed > in_transit:
            raise QuantityExceedsError(
                f"Cannot fail {quantity_failed}, only {in_transit} in transit",
                {"requested": quantity_failed, "in_transit": in_transit},
            )

        task.failure_reason = reason
        task.quantity_failed += quantity_failed
        task.failed_at = datetime.utcnow()
        task.last_updated_by = actor_id

        await self._record_status_change(
            task,
            DeliveryStatus.FAILED,
            actor_id,
            reason=reason,
            metadata={
                "idempotency_key": idempotency_key,
                "payload_hash": payload_hash,
                "quantity_failed": quantity_failed,
            } if idempotency_key else {"quantity_failed": quantity_failed},
        )

        # If there's still in-transit quantity, move back to IN_TRANSIT
        remaining_in_transit = in_transit - quantity_failed
        if remaining_in_transit > 0:
            await self._record_status_change(
                task,
                DeliveryStatus.IN_TRANSIT,
                actor_id,
                reason=f"Failure reported ({quantity_failed} units), {remaining_in_transit} still in transit",
                metadata={},
            )
        else:
            # All failed - no more in transit
            pass

        await self.session.commit()
        return task

    async def report_discrepancy(
        self,
        task_id: UUID,
        actor_id: UUID,
        reason: str,
        quantity: int,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Report a delivery discrepancy (wrong quantity, damaged goods, etc.)."""
        if not reason or not reason.strip():
            raise DeliveryError(
                "Discrepancy reason is required",
                "DISCREPANCY_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "reason": reason, "quantity": quantity
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "discrepancy", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status not in (DeliveryStatus.IN_TRANSIT, DeliveryStatus.PARTIALLY_DELIVERED, DeliveryStatus.DELIVERED):
            raise DeliveryError(
                f"Task must be in transit or delivered for discrepancy, current: {task.status.value}",
                "INVALID_STATE_FOR_DISCREPANCY",
                {"status": task.status.value},
            )

        if quantity <= 0:
            raise DeliveryError(
                "Discrepancy quantity must be positive",
                "INVALID_QUANTITY",
                {"quantity": quantity},
            )

        task.discrepancy_reason = reason
        task.discrepancy_quantity = quantity
        task.last_updated_by = actor_id

        await self._record_status_change(
            task,
            DeliveryStatus.DISCREPANCY_REPORTED,
            actor_id,
            reason=reason,
            metadata={
                "idempotency_key": idempotency_key,
                "payload_hash": payload_hash,
                "discrepancy_quantity": quantity,
            } if idempotency_key else {"discrepancy_quantity": quantity},
        )

        await self.session.commit()
        return task

    # ════════════════════════════════════════════════════════════════════════
    # Returns
    # ════════════════════════════════════════════════════════════════════════

    async def initiate_return(
        self,
        task_id: UUID,
        actor_id: UUID,
        quantity: int,
        reason: str,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Initiate a return of delivered goods."""
        if not reason or not reason.strip():
            raise DeliveryError(
                "Return reason is required",
                "RETURN_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "reason": reason, "quantity": quantity
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "return", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status not in (DeliveryStatus.DELIVERED, DeliveryStatus.PARTIALLY_DELIVERED, DeliveryStatus.DISCREPANCY_REPORTED):
            raise DeliveryError(
                f"Task must be delivered for return, current: {task.status.value}",
                "INVALID_STATE_FOR_RETURN",
                {"status": task.status.value},
            )

        if quantity <= 0:
            raise DeliveryError(
                "Return quantity must be positive",
                "INVALID_QUANTITY",
                {"quantity": quantity},
            )

        if quantity > task.quantity_delivered - task.quantity_returned:
            raise QuantityExceedsError(
                f"Cannot return {quantity}, only {task.quantity_delivered - task.quantity_returned} delivered",
                {"requested": quantity, "delivered": task.quantity_delivered - task.quantity_returned},
            )

        task.return_reason = reason
        task.last_updated_by = actor_id

        await self._record_status_change(
            task,
            DeliveryStatus.RETURN_INITIATED,
            actor_id,
            reason=reason,
            metadata={
                "idempotency_key": idempotency_key,
                "payload_hash": payload_hash,
                "return_quantity": quantity,
            } if idempotency_key else {"return_quantity": quantity},
        )

        await self.session.commit()
        return task

    async def confirm_return(
        self,
        task_id: UUID,
        actor_id: UUID,
        quantity: int,
        condition: str,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Confirm return of goods (moves back to available if good condition)."""
        if not condition:
            raise DeliveryError(
                "Condition is required (good, damaged, expired)",
                "CONDITION_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "quantity": quantity, "condition": condition
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "confirm_return", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status != DeliveryStatus.RETURN_INITIATED:
            raise DeliveryError(
                f"Task must be RETURN_INITIATED for confirmation, current: {task.status.value}",
                "INVALID_STATE_FOR_RETURN_CONFIRM",
                {"status": task.status.value},
            )

        if quantity <= 0:
            raise DeliveryError(
                "Return confirmation quantity must be positive",
                "INVALID_QUANTITY",
                {"quantity": quantity},
            )

        if quantity > task.quantity_delivered - task.quantity_returned:
            raise QuantityExceedsError(
                f"Cannot confirm return of {quantity}, only {task.quantity_delivered - task.quantity_returned} pending",
                {"requested": quantity, "pending": task.quantity_delivered - task.quantity_returned},
            )

        # Update task
        task.quantity_returned += quantity
        task.return_confirmed_at = datetime.utcnow()
        task.return_confirmed_by = actor_id
        task.last_updated_by = actor_id

        # If condition is good, move inventory back to available
        if condition == "good":
            allocation = await self._allocation_service.get_allocation(task.allocation_id)
            if allocation:
                # Use allocation service to release returned goods
                # We'll create a custom release for returns
                from app.optimization.persistence.models import InventoryBatch
                stmt = select(InventoryBatch).where(InventoryBatch.id == allocation.batch_id).with_for_update()
                result = await self.session.execute(stmt)
                batch = result.scalar_one_or_none()

                if batch:
                    batch.quantity_delivered -= quantity
                    batch.quantity_available += quantity
                    batch.updated_at = datetime.utcnow()

                    # Create RETURN movement
                    await self._create_movement(
                        batch_id=batch.id,
                        organization_id=task.organization_id,
                        movement_type=MovementType.RETURN,
                        quantity=quantity,
                        quantity_before=batch.quantity_available - quantity,
                        quantity_after=batch.quantity_available,
                        reference_type="delivery_task",
                        reference_id=task.id,
                        actor_id=actor_id,
                        notes=f"Returned goods confirmed in good condition for task {task.id}",
                    )

        # If all returned, mark as RETURNED
        if task.quantity_returned >= task.quantity_delivered:
            await self._record_status_change(
                task,
                DeliveryStatus.RETURNED,
                actor_id,
                reason=f"All delivered goods returned ({condition})",
                metadata={
                    "idempotency_key": idempotency_key,
                    "payload_hash": payload_hash,
                    "quantity": quantity,
                    "condition": condition,
                } if idempotency_key else {"quantity": quantity, "condition": condition},
            )
        else:
            # Partial return - go back to DELIVERED or PARTIALLY_DELIVERED
            await self._record_status_change(
                task,
                DeliveryStatus.PARTIALLY_DELIVERED if task.quantity_delivered > task.quantity else DeliveryStatus.DELIVERED,
                actor_id,
                reason=f"Partial return confirmed ({quantity} units, {condition})",
                metadata={
                    "idempotency_key": idempotency_key,
                    "payload_hash": payload_hash,
                    "quantity": quantity,
                    "condition": condition,
                } if idempotency_key else {"quantity": quantity, "condition": condition},
            )

        await self.session.commit()
        return task

    # ════════════════════════════════════════════════════════════════════════
    # Reassignment and Cancellation
    # ════════════════════════════════════════════════════════════════════════

    async def reassign_volunteer(
        self,
        task_id: UUID,
        actor_id: UUID,
        volunteer_id: UUID,
        reason: str,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Reassign a delivery task to a different volunteer."""
        if not reason or not reason.strip():
            raise DeliveryError(
                "Reassignment reason is required",
                "REASSIGNMENT_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "volunteer_id": str(volunteer_id), "reason": reason
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "reassign", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status not in (DeliveryStatus.ASSIGNED, DeliveryStatus.ACCEPTED, DeliveryStatus.ASSIGNMENT_REJECTED, DeliveryStatus.REASSIGNMENT_REQUIRED):
            raise DeliveryError(
                f"Task must be in assignable state for reassignment, current: {task.status.value}",
                "INVALID_STATE_FOR_REASSIGNMENT",
                {"status": task.status.value},
            )

        # Cannot reassign if goods already picked up (custody exists)
        if task.quantity_picked_up > 0:
            raise DeliveryError(
                "Cannot reassign task after pickup - goods are in volunteer custody",
                "CUSTODY_EXISTS",
                {"quantity_picked_up": task.quantity_picked_up},
            )

        # Verify new volunteer eligibility
        volunteer = await self._volunteer_service.get_volunteer(volunteer_id)
        if not volunteer:
            raise VolunteerNotEligibleError(f"Volunteer {volunteer_id} not found")

        if volunteer.organization_id != task.organization_id:
            raise VolunteerNotEligibleError(
                f"Volunteer belongs to different organization",
                {"volunteer_org": str(volunteer.organization_id), "task_org": str(task.organization_id)},
            )

        eligibility = await self._volunteer_service.check_eligibility(
            volunteer_id,
            task_quantity=task.quantity,
        )

        if not eligibility["eligible"]:
            raise VolunteerNotEligibleError(
                f"New volunteer not eligible: {', '.join(eligibility['issues'])}",
                {"issues": eligibility["issues"]},
            )

        # Reassign
        task.assigned_volunteer_id = volunteer_id
        task.assigned_at = datetime.utcnow()
        task.assigned_by = actor_id
        task.last_updated_by = actor_id

        await self._record_status_change(
            task,
            DeliveryStatus.ASSIGNED,
            actor_id,
            reason=f"Reassigned to volunteer {volunteer_id}: {reason}",
            metadata={
                "idempotency_key": idempotency_key,
                "payload_hash": payload_hash,
                "reason": reason,
            } if idempotency_key else {"reason": reason},
        )

        await self.session.commit()
        return task

    async def cancel_task(
        self,
        task_id: UUID,
        actor_id: UUID,
        reason: str,
        idempotency_key: str | None = None,
    ) -> DeliveryTask:
        """Cancel a delivery task."""
        if not reason or not reason.strip():
            raise DeliveryError(
                "Cancellation reason is required",
                "CANCELLATION_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({
            "task_id": str(task_id), "actor_id": str(actor_id), "reason": reason
        }, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "cancel", payload_hash)
        if existing:
            stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id).with_for_update()
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()

        if not task:
            raise DeliveryTaskNotFoundError(task_id)

        if task.status in (DeliveryStatus.DELIVERED, DeliveryStatus.RETURNED, DeliveryStatus.CANCELLED):
            raise DeliveryError(
                f"Task cannot be cancelled in state {task.status.value}",
                "INVALID_STATE_FOR_CANCELLATION",
                {"status": task.status.value},
            )

        # If goods are picked up, need to handle inventory
        if task.quantity_picked_up > 0:
            # Cancel the allocation (releases in-transit/reserved)
            await self._allocation_service.cancel_allocation(
                allocation_id=task.allocation_id,
                actor_id=actor_id,
                reason=f"Delivery task cancelled: {reason}",
                idempotency_key=idempotency_key,
            )

        task.cancelled_at = datetime.utcnow()
        task.last_updated_by = actor_id

        await self._record_status_change(
            task,
            DeliveryStatus.CANCELLED,
            actor_id,
            reason=reason,
            metadata={
                "idempotency_key": idempotency_key,
                "payload_hash": payload_hash,
            } if idempotency_key else {},
        )

        await self.session.commit()
        return task

    # ════════════════════════════════════════════════════════════════════════
    # Queries
    # ════════════════════════════════════════════════════════════════════════

    async def get_task(self, task_id: UUID) -> DeliveryTask | None:
        """Get delivery task by ID."""
        stmt = select(DeliveryTask).where(DeliveryTask.id == task_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_task_by_allocation(self, allocation_id: UUID) -> DeliveryTask | None:
        """Get delivery task by allocation ID."""
        stmt = select(DeliveryTask).where(DeliveryTask.allocation_id == allocation_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_task_history(self, task_id: UUID) -> list[DeliveryStatusHistory]:
        """Get status history for a delivery task."""
        stmt = select(DeliveryStatusHistory).where(
            DeliveryStatusHistory.delivery_task_id == task_id
        ).order_by(DeliveryStatusHistory.created_at)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_tasks(
        self,
        organization_id: UUID,
        *,
        status: DeliveryStatus | None = None,
        volunteer_id: UUID | None = None,
        allocation_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DeliveryTask], int]:
        """List delivery tasks with pagination."""
        from sqlalchemy import func as sql_func

        stmt = select(DeliveryTask).where(DeliveryTask.organization_id == organization_id)
        count_stmt = select(sql_func.count()).where(DeliveryTask.organization_id == organization_id)

        if status:
            stmt = stmt.where(DeliveryTask.status == status)
            count_stmt = count_stmt.where(DeliveryTask.status == status)

        if volunteer_id:
            stmt = stmt.where(DeliveryTask.assigned_volunteer_id == volunteer_id)
            count_stmt = count_stmt.where(DeliveryTask.assigned_volunteer_id == volunteer_id)

        if allocation_id:
            stmt = stmt.where(DeliveryTask.allocation_id == allocation_id)
            count_stmt = count_stmt.where(DeliveryTask.allocation_id == allocation_id)

        stmt = stmt.order_by(DeliveryTask.created_at.desc()).limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        tasks = list(result.scalars().all())

        count_result = await self.session.execute(count_stmt)
        total = count_result.scalar_one()

        return tasks, total