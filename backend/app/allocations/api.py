"""Allocation API endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.allocations.models import (
    AllocationApproveRequest,
    AllocationCancelRequest,
    AllocationListResponse,
    AllocationRejectRequest,
)
from app.allocations.service import (
    AllocationError,
    AllocationNotFoundError,
    AllocationService,
    CancellationError,
    FulfillmentError,
    InvalidTransitionError,
    ProposalNotFoundError,
    ReservationError,
    RevalidationError,
)
from app.api.dependencies import (
    DatabaseSession,
    IdempotencyKey,
    OrganizationID,
    Pagination,
)
from app.optimization.persistence.models import (
    OptimizationRun,
    ProposedAllocation,
)
from app.optimization.repositories.snapshot_builder import SyntheticSnapshotBuilder

router = APIRouter(prefix="/allocations", tags=["allocations"])


# ═════════════════════════════════════════════════════════════════════════
# Dependency Injection
# ═════════════════════════════════════════════════════════════════════════

async def get_allocation_service(
    session: AsyncSession = Depends(DatabaseSession),
) -> AllocationService:
    """Get allocation service with synthetic repositories for testing.
    
    In production, this would inject Rudra's actual InventoryBatchRepository
    and RequestRepository implementations.
    """
    builder = SyntheticSnapshotBuilder(inventory_count=20, request_count=10)
    return AllocationService(
        session=session,
        inventory_repo=builder,
        request_repo=builder,
    )


def get_actor_id(actor_id: str = Header(None, alias="X-Actor-ID")) -> UUID:
    """Extract actor ID from header (in production, from validated JWT)."""
    if actor_id:
        return UUID(actor_id)
    # Default system actor for testing
    return UUID("00000000-0000-0000-0000-000000000000")


# ═════════════════════════════════════════════════════════════════════════
# Proposal Endpoints
# ═════════════════════════════════════════════════════════════════════════

@router.get(
    "/proposals/{proposal_id}",
    summary="Get proposal details",
    description="Retrieve details of an optimization proposal before approval.",
)
async def get_proposal(
    proposal_id: UUID,
    session: AsyncSession = Depends(DatabaseSession),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get proposal details for review."""
    stmt = (
        select(ProposedAllocation)
        .join(OptimizationRun, ProposedAllocation.run_id == OptimizationRun.id)
        .where(
            ProposedAllocation.id == proposal_id,
            OptimizationRun.organization_id == org_id,
        )
    )
    result = await session.execute(stmt)
    proposal = result.scalar_one_or_none()

    if not proposal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal not found",
        )

    return {
        "id": str(proposal.id),
        "run_id": str(proposal.run_id),
        "request_id": str(proposal.request_id),
        "request_item_id": str(proposal.request_item_id),
        "batch_id": str(proposal.batch_id),
        "quantity": proposal.quantity,
        "unit_of_measure": proposal.unit_of_measure,
        "fill_rate": proposal.fill_rate,
        "priority_weight": proposal.priority_weight,
        "notes": proposal.explanation,
        "status": proposal.status.value,
        "created_at": proposal.created_at.isoformat() if proposal.created_at else None,
        "updated_at": proposal.updated_at.isoformat() if proposal.updated_at else None,
    }


@router.post(
    "/proposals/{proposal_id}/approve",
    status_code=status.HTTP_200_OK,
    summary="Approve a proposal",
    description="""
Approve an optimization proposal, creating an allocation in PROPOSED state.

Requires the `allocations:approve` permission.
The proposal must be in APPROVED state from the optimizer.
This is the FIRST approval step - it creates the allocation.
Stock is NOT reserved at this point.
""",
)
async def approve_proposal(
    proposal_id: UUID,
    request: AllocationApproveRequest | None = None,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Approve a proposal, creating an allocation in PROPOSED state."""
    try:
        allocation = await service.approve_proposal(
            proposal_id=proposal_id,
            actor_id=actor_id,
            idempotency_key=request.idempotency_key if request else idempotency_key,
        )
        return {
            "allocation_id": str(allocation.id),
            "proposal_id": str(proposal_id),
            "status": allocation.status.value,
            "message": "Proposal approved, allocation created in PROPOSED state",
        }
    except ProposalNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except AllocationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/proposals/{proposal_id}/reject",
    status_code=status.HTTP_200_OK,
    summary="Reject a proposal",
    description="""
Reject an optimization proposal.

Requires the `allocations:approve` permission.
A rejection reason is required.
""",
)
async def reject_proposal(
    proposal_id: UUID,
    request: AllocationRejectRequest,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Reject a proposal."""
    try:
        await service.reject_proposal(
            proposal_id=proposal_id,
            actor_id=actor_id,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "proposal_id": str(proposal_id),
            "status": "rejected",
            "message": "Proposal rejected",
        }
    except ProposalNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except AllocationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


# ═════════════════════════════════════════════════════════════════════════
# Allocation Endpoints
# ═════════════════════════════════════════════════════════════════════════

@router.get(
    "/allocations/{allocation_id}",
    summary="Get allocation details",
    description="Retrieve details of an allocation by ID.",
)
async def get_allocation(
    allocation_id: UUID,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get allocation details by ID."""
    allocation = await service.get_allocation(allocation_id)
    if not allocation or allocation.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Allocation not found",
        )

    history = await service.get_allocation_history(allocation_id)

    return {
        "id": str(allocation.id),
        "proposal_id": str(allocation.proposal_id),
        "organization_id": str(allocation.organization_id),
        "batch_id": str(allocation.batch_id),
        "request_id": str(allocation.request_id),
        "request_item_id": str(allocation.request_item_id),
        "quantity": allocation.quantity,
        "unit_of_measure": allocation.unit_of_measure,
        "status": allocation.status.value,
        "approved_by": str(allocation.approved_by) if allocation.approved_by else None,
        "approved_at": allocation.approved_at.isoformat() if allocation.approved_at else None,
        "rejection_reason": allocation.rejection_reason,
        "reserved_at": allocation.reserved_at.isoformat() if allocation.reserved_at else None,
        "reservation_failure_reason": allocation.reservation_failure_reason,
        "quantity_fulfilled": allocation.quantity_fulfilled,
        "fulfilled_at": allocation.fulfilled_at.isoformat() if allocation.fulfilled_at else None,
        "cancelled_at": allocation.cancelled_at.isoformat() if allocation.cancelled_at else None,
        "cancelled_by": str(allocation.cancelled_by) if allocation.cancelled_by else None,
        "cancellation_reason": allocation.cancellation_reason,
        "expires_at": allocation.expires_at.isoformat() if allocation.expires_at else None,
        "stale_at": allocation.stale_at.isoformat() if allocation.stale_at else None,
        "meta": allocation.meta,
        "created_at": allocation.created_at.isoformat() if allocation.created_at else None,
        "updated_at": allocation.updated_at.isoformat() if allocation.updated_at else None,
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


@router.post(
    "/allocations/{allocation_id}/approve",
    status_code=status.HTTP_200_OK,
    summary="Approve an allocation (move from PROPOSED to APPROVED)",
    description="""
Approve an allocation that is in PROPOSED state, moving it to APPROVED state.

Requires the `allocations:approve` permission.
This is the SECOND approval step - the first was proposal approval.
After this, the allocation can be reserved.
""",
)
async def approve_allocation(
    allocation_id: UUID,
    request: AllocationApproveRequest | None = None,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Approve an allocation (PROPOSED -> APPROVED)."""
    try:
        allocation = await service.approve_allocation(
            allocation_id=allocation_id,
            actor_id=actor_id,
            idempotency_key=request.idempotency_key if request else idempotency_key,
        )
        return {
            "allocation_id": str(allocation.id),
            "status": allocation.status.value,
            "approved_at": allocation.approved_at.isoformat() if allocation.approved_at else None,
            "message": "Allocation approved, ready for reservation",
        }
    except AllocationNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except InvalidTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except AllocationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/allocations/{allocation_id}/reject",
    status_code=status.HTTP_200_OK,
    summary="Reject an allocation",
    description="""
Reject an allocation that is in PROPOSED or APPROVED state.

Requires the `allocations:approve` permission.
A rejection reason is required.
""",
)
async def reject_allocation(
    allocation_id: UUID,
    request: AllocationRejectRequest,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Reject an allocation."""
    try:
        allocation = await service.reject_allocation(
            allocation_id=allocation_id,
            actor_id=actor_id,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "allocation_id": str(allocation.id),
            "status": allocation.status.value,
            "message": "Allocation rejected",
        }
    except AllocationNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except InvalidTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except AllocationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/allocations/{allocation_id}/reserve",
    status_code=status.HTTP_200_OK,
    summary="Reserve inventory for an approved allocation",
    description="""
Reserve inventory for an approved allocation (APPROVED -> RESERVED).

This performs revalidation and atomically reserves the inventory.
Requires the `allocations:manage` permission.
""",
)
async def reserve_allocation(
    allocation_id: UUID,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Reserve inventory for an approved allocation."""
    try:
        allocation = await service.reserve_allocation(
            allocation_id=allocation_id,
            actor_id=actor_id,
        )
        return {
            "allocation_id": str(allocation.id),
            "status": allocation.status.value,
            "reserved_at": allocation.reserved_at.isoformat() if allocation.reserved_at else None,
            "expires_at": allocation.expires_at.isoformat() if allocation.expires_at else None,
            "message": "Inventory reserved successfully",
        }
    except AllocationNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except InvalidTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except RevalidationError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )
    except ReservationError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.message,
        )
    except AllocationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/allocations/{allocation_id}/fulfill",
    status_code=status.HTTP_200_OK,
    summary="Fulfill an allocation (partial or full)",
    description="""
Record fulfillment of a reserved allocation.

Can be called multiple times for partial fulfillment.
Moves allocation to PARTIALLY_FULFILLED or FULFILLED state.
""",
)
async def fulfill_allocation(
    allocation_id: UUID,
    quantity: int = Query(..., gt=0, description="Quantity to fulfill"),
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Record fulfillment of an allocation."""
    try:
        allocation = await service.fulfill_allocation(
            allocation_id=allocation_id,
            actor_id=actor_id,
            quantity=quantity,
        )
        return {
            "allocation_id": str(allocation.id),
            "status": allocation.status.value,
            "quantity_fulfilled": allocation.quantity_fulfilled,
            "quantity_remaining": allocation.quantity - allocation.quantity_fulfilled,
            "fulfilled_at": allocation.fulfilled_at.isoformat() if allocation.fulfilled_at else None,
        }
    except AllocationNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except InvalidTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except FulfillmentError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except AllocationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/allocations/{allocation_id}/cancel",
    status_code=status.HTTP_200_OK,
    summary="Cancel an allocation",
    description="""
Cancel an eligible allocation.

Behavior by state:
- PROPOSED, APPROVED: Cancel without inventory changes
- RESERVED: Release reserved quantity back to available
- PARTIALLY_FULFILLED: Release only unfulfilled reserved quantity
- FULFILLED: Rejected (cannot cancel delivered goods)

Requires the `allocations:manage` permission.
A cancellation reason is required.
""",
)
async def cancel_allocation(
    allocation_id: UUID,
    request: AllocationCancelRequest,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Cancel an allocation."""
    try:
        allocation = await service.cancel_allocation(
            allocation_id=allocation_id,
            actor_id=actor_id,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "allocation_id": str(allocation.id),
            "status": allocation.status.value,
            "cancelled_at": allocation.cancelled_at.isoformat() if allocation.cancelled_at else None,
            "cancellation_reason": allocation.cancellation_reason,
        }
    except AllocationNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except InvalidTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except CancellationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except AllocationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.get(
    "/allocations/{allocation_id}/history",
    summary="Get allocation status history",
    description="Retrieve the full status transition history for an allocation.",
)
async def get_allocation_history(
    allocation_id: UUID,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get allocation status history."""
    allocation = await service.get_allocation(allocation_id)
    if not allocation or allocation.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Allocation not found",
        )

    history = await service.get_allocation_history(allocation_id)

    return {
        "allocation_id": str(allocation.id),
        "current_status": allocation.status.value,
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


@router.get(
    "/allocations",
    summary="List allocations",
    description="List allocations for the authenticated organization with pagination and optional status filter.",
)
async def list_allocations(
    pagination: Pagination,
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """List allocations for the organization."""
    from app.allocations.models import AllocationListDTO, AllocationStatus

    status_enum = None
    if status_filter:
        try:
            status_enum = AllocationStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    allocations, total = await service.list_allocations(
        organization_id=org_id,
        status=status_enum,
        limit=pagination.limit,
        offset=pagination.offset,
    )

    return AllocationListResponse(
        items=[
            AllocationListDTO(
                id=a.id,
                proposal_id=a.proposal_id,
                organization_id=a.organization_id,
                batch_id=a.batch_id,
                request_id=a.request_id,
                request_item_id=a.request_item_id,
                quantity=a.quantity,
                unit_of_measure=a.unit_of_measure,
                status=a.status,
                created_at=a.created_at,
                updated_at=a.updated_at,
            )
            for a in allocations
        ],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "/allocations/{allocation_id}/revalidate",
    summary="Revalidate an allocation",
    description="""
Revalidate an allocation before approval or reservation.

Checks inventory availability, request eligibility, and other constraints.
""",
)
async def revalidate_allocation(
    allocation_id: UUID,
    service: AllocationService = Depends(get_allocation_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Revalidate an allocation."""
    try:
        result = await service.revalidate_allocation(
            allocation_id=allocation_id,
            actor_id=actor_id,
        )
        return {
            "allocation_id": str(allocation_id),
            **result,
        }
    except AllocationNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except RevalidationError as e:
        return {
            "allocation_id": str(allocation_id),
            "valid": False,
            "issues": [e.message],
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# ═════════════════════════════════════════════════════════════════════════
# Admin / Scheduled Job Endpoints
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/admin/expire-reservations",
    status_code=status.HTTP_200_OK,
    summary="Process expired reservations (scheduled job)",
    description="""
Process all expired reservations and release their inventory.

This endpoint should be called by a scheduled job (e.g., cron, APScheduler).
Returns the count of expired allocations processed.
""",
)
async def expire_reservations(
    service: AllocationService = Depends(get_allocation_service),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Process expired reservations - called by scheduled job."""
    count = await service.expire_reservations(actor_id=actor_id)
    return {
        "expired_count": count,
        "message": f"Processed {count} expired reservations",
    }


@router.post(
    "/admin/mark-stale-proposals",
    status_code=status.HTTP_200_OK,
    summary="Mark stale proposals (scheduled job)",
    description="""
Mark proposals that have been in PROPOSED state past their expiry.

This endpoint should be called by a scheduled job.
Returns the count of stale proposals marked.
""",
)
async def mark_stale_proposals(
    service: AllocationService = Depends(get_allocation_service),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Mark stale proposals - called by scheduled job."""
    count = await service.mark_stale_proposals(actor_id=actor_id)
    return {
        "stale_count": count,
        "message": f"Marked {count} stale proposals",
    }
