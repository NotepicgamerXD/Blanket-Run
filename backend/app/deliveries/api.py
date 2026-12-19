"""Delivery API endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    DatabaseSession,
    IdempotencyKey,
    OrganizationID,
    Pagination,
)
from app.deliveries.models import (
    DeliveryAssignRequest,
    DeliveryAcceptRejectRequest,
    DeliveryCancelRequest,
    DeliveryConfirmRequest,
    DeliveryTaskCreateRequest,
    DeliveryDiscrepancyRequest,
    DeliveryFailRequest,
    DeliveryPickupRequest,
    DeliveryListResponse,
    DeliveryReassignRequest,
    DeliveryReturnConfirmRequest,
    DeliveryReturnRequest,
)
from app.deliveries.service import (
    DeliveryService,
    DeliveryError,
    DeliveryTaskNotFoundError,
    InvalidDeliveryTransitionError,
    VolunteerNotEligibleError,
    QuantityExceedsError,
    AllocationNotReadyError,
    IdempotencyConflictError,
)

router = APIRouter(prefix="/deliveries", tags=["deliveries"])


# Dependency injection
async def get_delivery_service(
    session: AsyncSession = Depends(DatabaseSession),
) -> DeliveryService:
    """Get delivery service."""
    return DeliveryService(session=session)


def get_actor_id(actor_id: str = Header(None, alias="X-Actor-ID")) -> UUID:
    """Extract actor ID from header (in production, from validated JWT)."""
    if actor_id:
        return UUID(actor_id)
    # Default system actor for testing
    return UUID("00000000-0000-0000-0000-000000000000")


# ═════════════════════════════════════════════════════════════════════════
# Delivery Task Endpoints
# ════════════════════════════════════════════════════════════════════════

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Create delivery task",
    description="Create a delivery task from a reserved allocation.",
)
async def create_delivery(
    request: DeliveryTaskCreateRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Create a delivery task from an allocation."""
    try:
        task = await service.create_delivery_task(
            organization_id=org_id,
            actor_id=actor_id,
            allocation_id=request.allocation_id,
            quantity=request.quantity,
            unit_of_measure=request.unit_of_measure,
            pickup_location=request.pickup_location,
            pickup_latitude=request.pickup_latitude,
            pickup_longitude=request.pickup_longitude,
            pickup_instructions=request.pickup_instructions,
            pickup_contact_name=request.pickup_contact_name,
            pickup_contact_phone=request.pickup_contact_phone,
            delivery_address=request.delivery_address,
            delivery_latitude=request.delivery_latitude,
            delivery_longitude=request.delivery_longitude,
            delivery_instructions=request.delivery_instructions,
            delivery_contact_name=request.delivery_contact_name,
            delivery_contact_phone=request.delivery_contact_phone,
            meta=request.meta,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "message": "Delivery task created successfully",
        }
    except AllocationNotReadyError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.get(
    "/{task_id}",
    summary="Get delivery task",
    description="Retrieve a delivery task by ID.",
)
async def get_delivery(
    task_id: UUID,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get delivery task by ID."""
    task = await service.get_task(task_id)
    if not task or task.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Delivery task not found",
        )

    history = await service.get_task_history(task_id)

    return {
        "id": str(task.id),
        "organization_id": str(task.organization_id),
        "allocation_id": str(task.allocation_id),
        "request_id": str(task.request_id),
        "request_item_id": str(task.request_item_id),
        "assigned_volunteer_id": str(task.assigned_volunteer_id) if task.assigned_volunteer_id else None,
        "quantity": task.quantity,
        "unit_of_measure": task.unit_of_measure,
        "pickup_location": task.pickup_location,
        "pickup_latitude": task.pickup_latitude,
        "pickup_longitude": task.pickup_longitude,
        "pickup_instructions": task.pickup_instructions,
        "pickup_contact_name": task.pickup_contact_name,
        "pickup_contact_phone": task.pickup_contact_phone,
        "delivery_address": task.delivery_address,
        "delivery_latitude": task.delivery_latitude,
        "delivery_longitude": task.delivery_longitude,
        "delivery_instructions": task.delivery_instructions,
        "delivery_contact_name": task.delivery_contact_name,
        "delivery_contact_phone": task.delivery_contact_phone,
        "status": task.status.value,
        "quantity_picked_up": task.quantity_picked_up,
        "quantity_delivered": task.quantity_delivered,
        "quantity_returned": task.quantity_returned,
        "quantity_failed": task.quantity_failed,
        "assigned_at": task.assigned_at.isoformat() if task.assigned_at else None,
        "accepted_at": task.accepted_at.isoformat() if task.accepted_at else None,
        "pickup_ready_at": task.pickup_ready_at.isoformat() if task.pickup_ready_at else None,
        "picked_up_at": task.picked_up_at.isoformat() if task.picked_up_at else None,
        "in_transit_at": task.in_transit_at.isoformat() if task.in_transit_at else None,
        "delivered_at": task.delivered_at.isoformat() if task.delivered_at else None,
        "failed_at": task.failed_at.isoformat() if task.failed_at else None,
        "cancelled_at": task.cancelled_at.isoformat() if task.cancelled_at else None,
        "returned_at": task.returned_at.isoformat() if task.returned_at else None,
        "failure_reason": task.failure_reason,
        "discrepancy_reason": task.discrepancy_reason,
        "discrepancy_quantity": task.discrepancy_quantity,
        "return_reason": task.return_reason,
        "return_confirmed_at": task.return_confirmed_at.isoformat() if task.return_confirmed_at else None,
        "return_confirmed_by": str(task.return_confirmed_by) if task.return_confirmed_by else None,
        "created_by": str(task.created_by),
        "assigned_by": str(task.assigned_by) if task.assigned_by else None,
        "last_updated_by": str(task.last_updated_by) if task.last_updated_by else None,
        "meta": task.meta,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        "status_history": [
            {
                "id": str(h.id),
                "from_status": h.from_status.value if h.from_status else None,
                "to_status": h.to_status.value,
                "actor_id": str(h.actor_id) if h.actor_id else None,
                "reason": h.reason,
                "meta": h.meta,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in history
        ],
    }


@router.get(
    "/",
    summary="List delivery tasks",
    description="List delivery tasks for the organization with pagination and filters.",
)
async def list_deliveries(
    pagination: Pagination,
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    volunteer_id: UUID | None = Query(None, description="Filter by volunteer"),
    allocation_id: UUID | None = Query(None, description="Filter by allocation"),
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """List delivery tasks for the organization."""
    from app.deliveries.models import DeliveryStatus

    status_enum = None
    if status_filter:
        try:
            status_enum = DeliveryStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    tasks, total = await service.list_tasks(
        organization_id=org_id,
        status=status_enum,
        volunteer_id=volunteer_id,
        allocation_id=allocation_id,
        limit=pagination.limit,
        offset=pagination.offset,
    )

    return {
        "items": [
            {
                "id": str(t.id),
                "organization_id": str(t.organization_id),
                "allocation_id": str(t.allocation_id),
                "request_id": str(t.request_id),
                "request_item_id": str(t.request_item_id),
                "assigned_volunteer_id": str(t.assigned_volunteer_id) if t.assigned_volunteer_id else None,
                "quantity": t.quantity,
                "unit_of_measure": t.unit_of_measure,
                "status": t.status.value,
                "created_at": t.created_at.isoformat() if t.created_at else None,
                "updated_at": t.updated_at.isoformat() if t.updated_at else None,
            }
            for t in tasks
        ],
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


# ═════════════════════════════════════════════════════════════════════════
# Assignment
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/{task_id}/assign",
    status_code=status.HTTP_200_OK,
    summary="Assign volunteer",
    description="Assign a volunteer to a delivery task.",
)
async def assign_volunteer(
    task_id: UUID,
    request: DeliveryAssignRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Assign a volunteer to a delivery task."""
    try:
        task = await service.assign_volunteer(
            task_id=task_id,
            actor_id=actor_id,
            volunteer_id=request.volunteer_id,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "assigned_volunteer_id": str(task.assigned_volunteer_id),
            "assigned_at": task.assigned_at.isoformat() if task.assigned_at else None,
            "message": "Volunteer assigned successfully",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except VolunteerNotEligibleError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


@router.post(
    "/{task_id}/accept-reject",
    status_code=status.HTTP_200_OK,
    summary="Accept or reject assignment",
    description="Volunteer accepts or rejects an assigned task.",
)
async def accept_reject_assignment(
    task_id: UUID,
    request: DeliveryAcceptRejectRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Volunteer accepts or rejects an assigned task."""
    try:
        task = await service.volunteer_accept_reject(
            task_id=task_id,
            actor_id=actor_id,
            volunteer_id=actor_id,  # In production, this would come from auth
            accept=request.accept,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "accepted_at": task.accepted_at.isoformat() if task.accepted_at else None,
            "message": "Assignment accepted" if request.accept else "Assignment rejected",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


# ═════════════════════════════════════════════════════════════════════════
# Pickup
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/{task_id}/pickup",
    status_code=status.HTTP_200_OK,
    summary="Confirm pickup",
    description="Confirm pickup of inventory (reserved -> in_transit).",
)
async def confirm_pickup(
    task_id: UUID,
    request: DeliveryPickupRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Confirm pickup of inventory."""
    try:
        task = await service.confirm_pickup(
            task_id=task_id,
            actor_id=actor_id,
            quantity=request.quantity,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "quantity_picked_up": task.quantity_picked_up,
            "picked_up_at": task.picked_up_at.isoformat() if task.picked_up_at else None,
            "message": f"Picked up {request.quantity} units",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except AllocationNotReadyError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except QuantityExceedsError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


# ═════════════════════════════════════════════════════════════════════════
# Delivery
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/{task_id}/deliver",
    status_code=status.HTTP_200_OK,
    summary="Confirm delivery",
    description="Confirm delivery of inventory (in_transit -> delivered).",
)
async def confirm_delivery(
    task_id: UUID,
    request: DeliveryConfirmRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Confirm delivery of inventory."""
    try:
        task = await service.confirm_delivery(
            task_id=task_id,
            actor_id=actor_id,
            quantity=request.quantity,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "quantity_delivered": task.quantity_delivered,
            "delivered_at": task.delivered_at.isoformat() if task.delivered_at else None,
            "message": f"Delivered {request.quantity} units",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except QuantityExceedsError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


# ═════════════════════════════════════════════════════════════════════════
# Failure and Discrepancy
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/{task_id}/fail",
    status_code=status.HTTP_200_OK,
    summary="Report failure",
    description="Report a delivery failure.",
)
async def report_failure(
    task_id: UUID,
    request: DeliveryFailRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Report a delivery failure."""
    try:
        task = await service.report_failure(
            task_id=task_id,
            actor_id=actor_id,
            reason=request.reason,
            quantity_failed=request.quantity_failed,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "quantity_failed": task.quantity_failed,
            "failed_at": task.failed_at.isoformat() if task.failed_at else None,
            "message": f"Failure reported: {request.reason}",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except QuantityExceedsError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


@router.post(
    "/{task_id}/discrepancy",
    status_code=status.HTTP_200_OK,
    summary="Report discrepancy",
    description="Report a delivery discrepancy (wrong quantity, damaged goods, etc.).",
)
async def report_discrepancy(
    task_id: UUID,
    request: DeliveryDiscrepancyRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Report a delivery discrepancy."""
    try:
        task = await service.report_discrepancy(
            task_id=task_id,
            actor_id=actor_id,
            reason=request.reason,
            quantity=request.quantity,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "discrepancy_quantity": task.discrepancy_quantity,
            "message": f"Discrepancy reported: {request.reason}",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


# ═════════════════════════════════════════════════════════════════════════
# Returns
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/{task_id}/return",
    status_code=status.HTTP_200_OK,
    summary="Initiate return",
    description="Initiate a return of delivered goods.",
)
async def initiate_return(
    task_id: UUID,
    request: DeliveryReturnRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Initiate a return of delivered goods."""
    try:
        task = await service.initiate_return(
            task_id=task_id,
            actor_id=actor_id,
            quantity=request.quantity,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "message": f"Return initiated: {request.reason}",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except QuantityExceedsError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


@router.post(
    "/{task_id}/return/confirm",
    status_code=status.HTTP_200_OK,
    summary="Confirm return",
    description="Confirm return of goods (moves back to available if good condition).",
)
async def confirm_return(
    task_id: UUID,
    request: DeliveryReturnConfirmRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Confirm return of goods."""
    try:
        task = await service.confirm_return(
            task_id=task_id,
            actor_id=actor_id,
            quantity=request.quantity,
            condition=request.condition,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "quantity_returned": task.quantity_returned,
            "return_confirmed_at": task.return_confirmed_at.isoformat() if task.return_confirmed_at else None,
            "message": f"Return confirmed: {request.quantity} units ({request.condition})",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except QuantityExceedsError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


# ═════════════════════════════════════════════════════════════════════════
# Reassignment and Cancellation
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/{task_id}/reassign",
    status_code=status.HTTP_200_OK,
    summary="Reassign volunteer",
    description="Reassign a delivery task to a different volunteer.",
)
async def reassign_volunteer(
    task_id: UUID,
    request: DeliveryReassignRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Reassign a delivery task to a different volunteer."""
    try:
        task = await service.reassign_volunteer(
            task_id=task_id,
            actor_id=actor_id,
            volunteer_id=request.volunteer_id,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "assigned_volunteer_id": str(task.assigned_volunteer_id),
            "message": f"Task reassigned to volunteer {request.volunteer_id}",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except VolunteerNotEligibleError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


@router.post(
    "/{task_id}/cancel",
    status_code=status.HTTP_200_OK,
    summary="Cancel delivery task",
    description="Cancel a delivery task.",
)
async def cancel_task(
    task_id: UUID,
    request: DeliveryCancelRequest,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Cancel a delivery task."""
    try:
        task = await service.cancel_task(
            task_id=task_id,
            actor_id=actor_id,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "task_id": str(task.id),
            "status": task.status.value,
            "cancelled_at": task.cancelled_at.isoformat() if task.cancelled_at else None,
            "message": f"Task cancelled: {request.reason}",
        }
    except DeliveryTaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except DeliveryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except IdempotencyConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )


# ═════════════════════════════════════════════════════════════════════════
# History
# ═════════════════════════════════════════════════════════════════════════

@router.get(
    "/{task_id}/history",
    summary="Get delivery task history",
    description="Retrieve the full status transition history for a delivery task.",
)
async def get_task_history(
    task_id: UUID,
    service: DeliveryService = Depends(get_delivery_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get delivery task status history."""
    task = await service.get_task(task_id)
    if not task or task.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Delivery task not found",
        )

    history = await service.get_task_history(task_id)

    return {
        "task_id": str(task.id),
        "current_status": task.status.value,
        "history": [
            {
                "id": str(h.id),
                "from_status": h.from_status.value if h.from_status else None,
                "to_status": h.to_status.value,
                "actor_id": str(h.actor_id) if h.actor_id else None,
                "reason": h.reason,
                "meta": h.meta,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in history
        ],
    }