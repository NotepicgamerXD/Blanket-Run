"""Inventory API endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    CurrentOrganization,
    CurrentUser,
    DatabaseSession,
    IdempotencyKey,
    OrganizationID,
    Pagination,
    require_perm,
)
from app.inventory.models import (
    InventoryBatch,
    InventoryBatchStatus,
    InventoryMovement,
    MovementType,
)
from app.inventory.service import (
    InventoryService,
    InventoryError,
    BatchNotFoundError,
    InsufficientStockError,
    InvalidBatchStateError,
)

router = APIRouter(prefix="/inventory", tags=["inventory"])


# Dependency injection
async def get_inventory_service(
    session: AsyncSession = Depends(DatabaseSession),
) -> InventoryService:
    """Get inventory service."""
    return InventoryService(session=session)


# ═══════════════════════════════════════════════════════════════════════════
# Batch Endpoints
# ═════════════════════════════════════════════════════════════════════════

@router.post(
    "/batches",
    status_code=status.HTTP_201_CREATED,
    summary="Create inventory batch",
    description="Create a new inventory batch (e.g., from donation receipt).",
)
async def create_batch(
    sku: str = Query(..., description="SKU"),
    name: str = Query(..., description="Item name"),
    category: str = Query(..., description="Item category"),
    unit_of_measure: str = Query(..., description="Unit of measure"),
    quantity_total: int = Query(..., ge=0, description="Total quantity"),
    quantity_available: int | None = Query(None, ge=0, description="Available quantity"),
    location: str | None = Query(None, description="Storage location"),
    latitude: float | None = Query(None, description="Latitude"),
    longitude: float | None = Query(None, description="Longitude"),
    expiration_date: str | None = Query(None, description="Expiration date (YYYY-MM-DD)"),
    received_date: str | None = Query(None, description="Received date (YYYY-MM-DD)"),
    item_id: str | None = Query(None, description="Item catalog ID"),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Create a new inventory batch."""
    from datetime import date
    from uuid import UUID

    try:
        batch = await service.create_batch(
            organization_id=org_id,
            sku=sku,
            name=name,
            category=category,
            unit_of_measure=unit_of_measure,
            quantity_total=quantity_total,
            quantity_available=quantity_available,
            location=location,
            latitude=latitude,
            longitude=longitude,
            expiration_date=date.fromisoformat(expiration_date) if expiration_date else None,
            received_date=date.fromisoformat(received_date) if received_date else None,
            item_id=UUID(item_id) if item_id else None,
            actor_id=UUID(actor_id) if actor_id else None,
        )
        return {
            "batch_id": str(batch.id),
            "status": batch.status.value,
            "message": "Inventory batch created successfully",
        }
    except InventoryError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.get(
    "/batches/{batch_id}",
    summary="Get inventory batch",
    description="Retrieve an inventory batch by ID.",
)
async def get_batch(
    batch_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get inventory batch by ID."""
    batch = await service.get_batch(org_id, batch_id)
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory batch not found",
        )
    return {
        "id": str(batch.id),
        "organization_id": str(batch.organization_id),
        "sku": batch.sku,
        "name": batch.name,
        "category": batch.category,
        "unit_of_measure": batch.unit_of_measure,
        "quantity_total": batch.quantity_total,
        "quantity_available": batch.quantity_available,
        "quantity_reserved": batch.quantity_reserved,
        "quantity_in_transit": batch.quantity_in_transit,
        "quantity_delivered": batch.quantity_delivered,
        "status": batch.status.value,
        "location": batch.location,
        "latitude": batch.latitude,
        "longitude": batch.longitude,
        "expiration_date": batch.expiration_date.isoformat() if batch.expiration_date else None,
        "received_date": batch.received_date.isoformat() if batch.received_date else None,
        "created_at": batch.created_at.isoformat() if batch.created_at else None,
        "updated_at": batch.updated_at.isoformat() if batch.updated_at else None,
    }


@router.get(
    "/batches",
    summary="List inventory batches",
    description="List inventory batches for the organization with pagination and filters.",
)
async def list_batches(
    pagination: Pagination,
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    location: str | None = Query(None, description="Filter by location"),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """List inventory batches for the organization."""
    from app.inventory.models import InventoryBatchStatus

    status_enum = None
    if status_filter:
        try:
            status_enum = InventoryBatchStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    batches = await service.list_batches(
        organization_id=org_id,
        status=status_enum,
        location=location,
        limit=pagination.limit,
        offset=pagination.offset,
    )

    return {
        "items": [
            {
                "id": str(b.id),
                "sku": b.sku,
                "name": b.name,
                "category": b.category,
                "unit_of_measure": b.unit_of_measure,
                "quantity_total": b.quantity_total,
                "quantity_available": b.quantity_available,
                "quantity_reserved": b.quantity_reserved,
                "quantity_in_transit": b.quantity_in_transit,
                "quantity_delivered": b.quantity_delivered,
                "status": b.status.value,
                "location": b.location,
                "expiration_date": b.expiration_date.isoformat() if b.expiration_date else None,
            }
            for b in batches
        ],
        "total": len(batches),
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


# ═══════════════════════════════════════════════════════════════════════════
# Movement Endpoints
# ══════════════════════════════════════════════════════════════════════════

@router.get(
    "/batches/{batch_id}/movements",
    summary="Get inventory movements",
    description="Retrieve movement history for a batch.",
)
async def get_batch_movements(
    batch_id: UUID,
    limit: int = Query(100, ge=1, le=1000),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get inventory movements for a batch."""
    movements = await service.get_batch_movements(batch_id, limit=limit)
    return [
        {
            "id": str(m.id),
            "batch_id": str(m.batch_id),
            "type": m.type.value,
            "quantity": m.quantity,
            "quantity_before": m.quantity_before,
            "quantity_after": m.quantity_after,
            "reference_type": m.reference_type,
            "reference_id": str(m.reference_id) if m.reference_id else None,
            "actor_id": str(m.actor_id),
            "notes": m.notes,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in movements
    ]


@router.get(
    "/movements",
    summary="List inventory movements",
    description="List inventory movements for the organization.",
)
async def list_movements(
    limit: int = Query(1000, ge=1, le=10000),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """List inventory movements for the organization."""
    movements = await service.get_organization_movements(org_id, limit=limit)
    return [
        {
            "id": str(m.id),
            "batch_id": str(m.batch_id),
            "type": m.type.value,
            "quantity": m.quantity,
            "quantity_before": m.quantity_before,
            "quantity_after": m.quantity_after,
            "reference_type": m.reference_type,
            "reference_id": str(m.reference_id) if m.reference_id else None,
            "actor_id": str(m.actor_id),
            "notes": m.notes,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in movements
    ]


# ═══════════════════════════════════════════════════════════════════════════
# Reservation Endpoints
# ══════════════════════════════════════════════════════════════════════════

@router.post(
    "/batches/{batch_id}/reserve",
    status_code=status.HTTP_200_OK,
    summary="Reserve inventory",
    description="Reserve quantity from available stock.",
)
async def reserve_inventory(
    batch_id: UUID,
    quantity: int = Query(..., gt=0, description="Quantity to reserve"),
    reference_type: str = Query("allocation", description="Reference type"),
    reference_id: str | None = Query(None, description="Reference ID"),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Reserve quantity from available stock."""
    from uuid import UUID

    try:
        batch = await service.reserve_quantity(
            organization_id=org_id,
            batch_id=batch_id,
            quantity=quantity,
            actor_id=UUID(actor_id) if actor_id else None,
            reference_type=reference_type,
            reference_id=UUID(reference_id) if reference_id else None,
        )
        return {
            "batch_id": str(batch.id),
            "quantity_available": batch.quantity_available,
            "quantity_reserved": batch.quantity_reserved,
            "message": f"Reserved {quantity} units",
        }
    except (BatchNotFoundError, InvalidBatchStateError, InsufficientStockError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/batches/{batch_id}/release",
    status_code=status.HTTP_200_OK,
    summary="Release reservation",
    description="Release reserved quantity back to available.",
)
async def release_reservation(
    batch_id: UUID,
    quantity: int = Query(..., gt=0, description="Quantity to release"),
    reference_type: str = Query("allocation", description="Reference type"),
    reference_id: str | None = Query(None, description="Reference ID"),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Release reserved quantity back to available."""
    from uuid import UUID

    try:
        batch = await service.release_reservation(
            organization_id=org_id,
            batch_id=batch_id,
            quantity=quantity,
            actor_id=UUID(actor_id) if actor_id else None,
            reference_type=reference_type,
            reference_id=UUID(reference_id) if reference_id else None,
        )
        return {
            "batch_id": str(batch.id),
            "quantity_available": batch.quantity_available,
            "quantity_reserved": batch.quantity_reserved,
            "message": f"Released {quantity} units",
        }
    except (BatchNotFoundError, InventoryError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/batches/{batch_id}/pickup",
    status_code=status.HTTP_200_OK,
    summary="Record pickup",
    description="Record pickup of reserved inventory (reserved -> in_transit).",
)
async def record_pickup(
    batch_id: UUID,
    quantity: int = Query(..., gt=0, description="Quantity picked up"),
    reference_type: str = Query("delivery_task", description="Reference type"),
    reference_id: str | None = Query(None, description="Reference ID"),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Record pickup of inventory."""
    from uuid import UUID

    try:
        batch = await service.pickup_quantity(
            organization_id=org_id,
            batch_id=batch_id,
            quantity=quantity,
            actor_id=UUID(actor_id) if actor_id else None,
            reference_type=reference_type,
            reference_id=UUID(reference_id) if reference_id else None,
        )
        return {
            "batch_id": str(batch.id),
            "quantity_reserved": batch.quantity_reserved,
            "quantity_in_transit": batch.quantity_in_transit,
            "message": f"Picked up {quantity} units",
        }
    except (BatchNotFoundError, InsufficientStockError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/batches/{batch_id}/deliver",
    status_code=status.HTTP_200_OK,
    summary="Record delivery",
    description="Record delivery of in-transit inventory (in_transit -> delivered).",
)
async def record_delivery(
    batch_id: UUID,
    quantity: int = Query(..., gt=0, description="Quantity delivered"),
    reference_type: str = Query("delivery_task", description="Reference type"),
    reference_id: str | None = Query(None, description="Reference ID"),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Record delivery of inventory."""
    from uuid import UUID

    try:
        batch = await service.deliver_quantity(
            organization_id=org_id,
            batch_id=batch_id,
            quantity=quantity,
            actor_id=UUID(actor_id) if actor_id else None,
            reference_type=reference_type,
            reference_id=UUID(reference_id) if reference_id else None,
        )
        return {
            "batch_id": str(batch.id),
            "quantity_in_transit": batch.quantity_in_transit,
            "quantity_delivered": batch.quantity_delivered,
            "message": f"Delivered {quantity} units",
        }
    except (BatchNotFoundError, InsufficientStockError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/batches/{batch_id}/return",
    status_code=status.HTTP_200_OK,
    summary="Record return",
    description="Record return of delivered inventory.",
)
async def record_return(
    batch_id: UUID,
    quantity: int = Query(..., gt=0, description="Quantity returned"),
    condition: str = Query(..., description="Condition: good, damaged, expired"),
    reference_type: str = Query("return", description="Reference type"),
    reference_id: str | None = Query(None, description="Reference ID"),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Record return of inventory."""
    from uuid import UUID

    try:
        batch = await service.return_quantity(
            organization_id=org_id,
            batch_id=batch_id,
            quantity=quantity,
            condition=condition,
            actor_id=UUID(actor_id) if actor_id else None,
            reference_type=reference_type,
            reference_id=UUID(reference_id) if reference_id else None,
        )
        return {
            "batch_id": str(batch.id),
            "quantity_available": batch.quantity_available,
            "quantity_delivered": batch.quantity_delivered,
            "message": f"Returned {quantity} units ({condition})",
        }
    except (BatchNotFoundError, InventoryError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/batches/{batch_id}/adjust",
    status_code=status.HTTP_200_OK,
    summary="Adjust quantity",
    description="Adjust batch quantity (positive or negative).",
)
async def adjust_quantity(
    batch_id: UUID,
    adjustment: int = Query(..., description="Adjustment amount (positive or negative)"),
    reason: str = Query(..., description="Reason for adjustment"),
    reference_type: str = Query("adjustment", description="Reference type"),
    reference_id: str | None = Query(None, description="Reference ID"),
    service: InventoryService = Depends(get_inventory_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Adjust batch quantity."""
    from uuid import UUID

    try:
        batch = await service.adjust_quantity(
            organization_id=org_id,
            batch_id=batch_id,
            adjustment=adjustment,
            reason=reason,
            actor_id=UUID(actor_id) if actor_id else None,
            reference_type=reference_type,
            reference_id=UUID(reference_id) if reference_id else None,
        )
        return {
            "batch_id": str(batch.id),
            "quantity_total": batch.quantity_total,
            "quantity_available": batch.quantity_available,
            "message": f"Adjusted by {adjustment} units",
        }
    except (BatchNotFoundError, InventoryError, InsufficientStockError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )