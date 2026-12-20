"""Requests API endpoints."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    CurrentOrganization,
    CurrentUser,
    IdempotencyKey,
    Pagination,
    get_actor_id,
    get_db,
    get_organization_id,
    require_perm,
)
from app.requests.models import (
    Request,
    RequestStatus,
    RequestPriority,
    RequestItem,
)
from app.requests.service import (
    RequestService,
    RequestError,
    RequestNotFoundError,
    RequestItemNotFoundError,
    InvalidRequestStateError,
)

router = APIRouter(prefix="/requests", tags=["requests"])


# Dependency injection
async def get_request_service(
    session: AsyncSession = Depends(get_db),
) -> RequestService:
    """Get request service."""
    return RequestService(session=session)


# ══════════════════════════════════════════════════════════════════════════
# Request Endpoints
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Create request",
    description="Create a new shelter request.",
)
async def create_request(
    request_number: str = Query(..., description="Unique request number"),
    title: str = Query(..., description="Request title"),
    description: str | None = Query(None, description="Request description"),
    priority: str = Query("normal", description="Priority level"),
    needed_by: str | None = Query(None, description="Needed by date (YYYY-MM-DD)"),
    delivery_address: str | None = Query(None, description="Delivery address"),
    delivery_instructions: str | None = Query(None, description="Delivery instructions"),
    contact_name: str | None = Query(None, description="Contact name"),
    contact_phone: str | None = Query(None, description="Contact phone"),
    contact_email: str | None = Query(None, description="Contact email"),
    service: RequestService = Depends(get_request_service),
    org_id: UUID = Depends(get_organization_id),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Create a new request."""

    try:
        priority_enum = RequestPriority(priority)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid priority: {priority}",
        )

    needed_by_date = None
    if needed_by:
        try:
            needed_by_date = date.fromisoformat(needed_by)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid needed_by date format (use YYYY-MM-DD)",
            )

    try:
        request = await service.create_request(
            organization_id=org_id,
            actor_id=actor_id,
            request_number=request_number,
            title=title,
            description=description,
            priority=priority_enum,
            needed_by=needed_by_date,
            delivery_address=delivery_address,
            delivery_instructions=delivery_instructions,
            contact_name=contact_name,
            contact_phone=contact_phone,
            contact_email=contact_email,
        )
        return {
            "request_id": str(request.id),
            "request_number": request.request_number,
            "status": request.status.value,
            "message": "Request created successfully",
        }
    except RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.get(
    "/{request_id}",
    summary="Get request",
    description="Retrieve a request by ID.",
)
async def get_request(
    request_id: UUID,
    service: RequestService = Depends(get_request_service),
    org_id: UUID = Depends(get_organization_id),
) -> Any:
    """Get request by ID."""
    request = await service.get_request(org_id, request_id)
    if not request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Request not found",
        )

    items = []
    for item in request.items:
        items.append({
            "id": str(item.id),
            "sku": item.sku,
            "name": item.name,
            "category": item.category,
            "unit_of_measure": item.unit_of_measure,
            "quantity_requested": item.quantity_requested,
            "quantity_fulfilled": item.quantity_fulfilled,
            "quantity_allocated": item.quantity_allocated,
            "is_fulfilled": item.is_fulfilled,
        })

    return {
        "id": str(request.id),
        "request_number": request.request_number,
        "title": request.title,
        "description": request.description,
        "status": request.status.value,
        "priority": request.priority.value,
        "needed_by": request.needed_by.isoformat() if request.needed_by else None,
        "delivery_address": request.delivery_address,
        "delivery_instructions": request.delivery_instructions,
        "contact_name": request.contact_name,
        "contact_phone": request.contact_phone,
        "contact_email": request.contact_email,
        "created_by": str(request.created_by),
        "approved_by": str(request.approved_by) if request.approved_by else None,
        "approved_at": request.approved_at.isoformat() if request.approved_at else None,
        "items": items,
        "created_at": request.created_at.isoformat() if request.created_at else None,
        "updated_at": request.updated_at.isoformat() if request.updated_at else None,
    }


@router.get(
    "/",
    summary="List requests",
    description="List requests for the organization with pagination and filters.",
)
async def list_requests(
    pagination: Pagination,
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    priority: str | None = Query(None, description="Filter by priority"),
    session: AsyncSession = Depends(get_db),
    org_id: UUID = Depends(get_organization_id),
) -> Any:
    """List requests for the organization."""
    from sqlalchemy import func as sql_func
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    status_enum = None
    if status_filter:
        try:
            status_enum = RequestStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    priority_enum = None
    if priority:
        try:
            priority_enum = RequestPriority(priority)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid priority: {priority}",
            )

    base_stmt = select(Request).where(Request.organization_id == org_id)
    count_stmt = select(sql_func.count(Request.id)).where(Request.organization_id == org_id)
    if status_enum:
        base_stmt = base_stmt.where(Request.status == status_enum)
        count_stmt = count_stmt.where(Request.status == status_enum)
    if priority_enum:
        base_stmt = base_stmt.where(Request.priority == priority_enum)
        count_stmt = count_stmt.where(Request.priority == priority_enum)

    total = (await session.execute(count_stmt)).scalar() or 0
    rows = (
        await session.execute(
            base_stmt.options(selectinload(Request.items))
            .order_by(Request.created_at.desc())
            .limit(pagination.limit)
            .offset(pagination.offset)
        )
    ).scalars().all()

    return {
        "items": [
            {
                "id": str(r.id),
                "request_number": r.request_number,
                "title": r.title,
                "description": r.description,
                "status": r.status.value,
                "priority": r.priority.value,
                "needed_by": r.needed_by.isoformat() if r.needed_by else None,
                "delivery_address": r.delivery_address,
                "delivery_instructions": r.delivery_instructions,
                "contact_name": r.contact_name,
                "contact_phone": r.contact_phone,
                "contact_email": r.contact_email,
                "created_by": str(r.created_by),
                "approved_by": str(r.approved_by) if r.approved_by else None,
                "approved_at": r.approved_at.isoformat() if r.approved_at else None,
                "items": [
                    {
                        "id": str(item.id),
                        "sku": item.sku,
                        "name": item.name,
                        "category": item.category.value if hasattr(item.category, "value") else item.category,
                        "unit_of_measure": item.unit_of_measure.value if hasattr(item.unit_of_measure, "value") else item.unit_of_measure,
                        "quantity_requested": item.quantity_requested,
                        "quantity_fulfilled": item.quantity_fulfilled,
                        "quantity_allocated": item.quantity_allocated,
                        "is_fulfilled": item.is_fulfilled,
                    }
                    for item in r.items
                ],
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ],
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.post(
    "/{request_id}/submit",
    status_code=status.HTTP_200_OK,
    summary="Submit request",
    description="Submit a draft request for processing.",
)
async def submit_request(
    request_id: UUID,
    service: RequestService = Depends(get_request_service),
    org_id: UUID = Depends(get_organization_id),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Submit a request."""
    try:
        request = await service.submit_request(
            organization_id=org_id,
            request_id=request_id,
            actor_id=actor_id,
        )
        return {
            "request_id": str(request.id),
            "status": request.status.value,
            "message": "Request submitted successfully",
        }
    except (RequestNotFoundError, RequestError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/{request_id}/approve",
    status_code=status.HTTP_200_OK,
    summary="Approve request",
    description="Approve a submitted request.",
)
async def approve_request(
    request_id: UUID,
    service: RequestService = Depends(get_request_service),
    org_id: UUID = Depends(get_organization_id),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Approve a request."""
    try:
        request = await service.approve_request(
            organization_id=org_id,
            request_id=request_id,
            actor_id=actor_id,
        )
        return {
            "request_id": str(request.id),
            "status": request.status.value,
            "approved_at": request.approved_at.isoformat() if request.approved_at else None,
            "message": "Request approved successfully",
        }
    except (RequestNotFoundError, RequestError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/{request_id}/cancel",
    status_code=status.HTTP_200_OK,
    summary="Cancel request",
    description="Cancel a request.",
)
async def cancel_request(
    request_id: UUID,
    reason: str = Query(..., description="Cancellation reason"),
    service: RequestService = Depends(get_request_service),
    org_id: UUID = Depends(get_organization_id),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Cancel a request."""
    try:
        request = await service.cancel_request(
            organization_id=org_id,
            request_id=request_id,
            actor_id=actor_id,
            reason=reason,
        )
        return {
            "request_id": str(request.id),
            "status": request.status.value,
            "message": "Request cancelled successfully",
        }
    except (RequestNotFoundError, RequestError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


# ══════════════════════════════════════════════════════════════════════════
# Request Item Endpoints
# ══════════════════════════════════════════════════════════════════════════

@router.post(
    "/{request_id}/items",
    status_code=status.HTTP_201_CREATED,
    summary="Add request item",
    description="Add an item to a request.",
)
async def add_request_item(
    request_id: UUID,
    sku: str = Query(..., description="Item SKU"),
    name: str = Query(..., description="Item name"),
    unit_of_measure: str = Query(..., description="Unit of measure"),
    quantity_requested: int = Query(..., gt=0, description="Quantity requested"),
    category: str | None = Query(None, description="Item category"),
    description: str | None = Query(None, description="Item description"),
    item_id: str | None = Query(None, description="Item catalog ID"),
    service: RequestService = Depends(get_request_service),
    org_id: UUID = Depends(get_organization_id),
) -> Any:
    """Add an item to a request."""
    from uuid import UUID

    try:
        item = await service.add_item(
            organization_id=org_id,
            request_id=request_id,
            sku=sku,
            name=name,
            unit_of_measure=unit_of_measure,
            quantity_requested=quantity_requested,
            category=category,
            description=description,
            item_id=UUID(item_id) if item_id else None,
        )
        return {
            "item_id": str(item.id),
            "message": "Item added successfully",
        }
    except (RequestNotFoundError, RequestError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.patch(
    "/items/{item_id}",
    summary="Update request item",
    description="Update request item quantity.",
)
async def update_request_item(
    item_id: UUID,
    quantity_requested: int | None = Query(None, ge=0, description="New quantity requested"),
    service: RequestService = Depends(get_request_service),
) -> Any:
    """Update request item."""
    try:
        item = await service.update_item_quantity(
            item_id=item_id,
            quantity_requested=quantity_requested,
        )
        return {
            "item_id": str(item.id),
            "quantity_requested": item.quantity_requested,
            "message": "Item updated successfully",
        }
    except RequestItemNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.delete(
    "/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove request item",
    description="Remove an item from a request.",
)
async def remove_request_item(
    item_id: UUID,
    service: RequestService = Depends(get_request_service),
) -> None:
    """Remove an item from a request."""
    try:
        await service.remove_item(item_id)
    except RequestItemNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


# ══════════════════════════════════════════════════════════════════════════
# Fulfillment Endpoints
# ══════════════════════════════════════════════════════════════════════════

@router.post(
    "/items/{item_id}/allocate",
    status_code=status.HTTP_200_OK,
    summary="Allocate quantity",
    description="Allocate quantity to a request item (from allocation approval).",
)
async def allocate_item(
    item_id: UUID,
    quantity: int = Query(..., gt=0, description="Quantity to allocate"),
    service: RequestService = Depends(get_request_service),
    org_id: UUID = Depends(get_organization_id),
) -> Any:
    """Allocate quantity to a request item."""
    try:
        item = await service.allocate_quantity(
            organization_id=org_id,
            item_id=item_id,
            quantity=quantity,
        )
        return {
            "item_id": str(item.id),
            "quantity_allocated": item.quantity_allocated,
            "message": f"Allocated {quantity} units",
        }
    except (RequestItemNotFoundError, RequestError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/items/{item_id}/fulfill",
    status_code=status.HTTP_200_OK,
    summary="Fulfill quantity",
    description="Fulfill quantity for a request item (from delivery confirmation).",
)
async def fulfill_item(
    item_id: UUID,
    quantity: int = Query(..., gt=0, description="Quantity to fulfill"),
    service: RequestService = Depends(get_request_service),
    org_id: UUID = Depends(get_organization_id),
) -> Any:
    """Fulfill quantity for a request item."""
    try:
        item = await service.fulfill_quantity(
            organization_id=org_id,
            item_id=item_id,
            quantity=quantity,
        )
        return {
            "item_id": str(item.id),
            "quantity_fulfilled": item.quantity_fulfilled,
            "is_fulfilled": item.is_fulfilled,
            "message": f"Fulfilled {quantity} units",
        }
    except (RequestItemNotFoundError, RequestError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )