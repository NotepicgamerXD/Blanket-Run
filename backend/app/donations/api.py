"""Donations API endpoints."""

from __future__ import annotations

from datetime import datetime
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
from app.donations.models import (
    Donation,
    DonationStatus,
    DonationPriority,
    DonationItem,
)
from app.donations.service import (
    DonationService,
    DonationError,
    DonationNotFoundError,
    InvalidDonationStateError,
)
from app.inventory.service import InventoryService

router = APIRouter(prefix="/donations", tags=["donations"])


# Dependency injection
async def get_donation_service(
    session: AsyncSession = Depends(DatabaseSession),
) -> DonationService:
    """Get donation service."""
    inventory_service = InventoryService(session=session)
    return DonationService(session=session, inventory_service=inventory_service)


# ══════════════════════════════════════════════════════════════════════════
# Donation Endpoints
# ══════════════════════════════════════════════════════════════════════════

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Create donation",
    description="Create a new donation.",
)
async def create_donation(
    donation_number: str = Query(..., description="Unique donation number"),
    title: str = Query(..., description="Donation title"),
    description: str | None = Query(None, description="Donation description"),
    priority: str = Query("normal", description="Priority level"),
    donor_name: str | None = Query(None, description="Donor name"),
    donor_email: str | None = Query(None, description="Donor email"),
    donor_phone: str | None = Query(None, description="Donor phone"),
    donor_organization: str | None = Query(None, description="Donor organization"),
    scheduled_pickup_at: str | None = Query(None, description="Scheduled pickup (ISO format)"),
    pickup_address: str | None = Query(None, description="Pickup address"),
    pickup_contact_name: str | None = Query(None, description="Pickup contact name"),
    pickup_contact_phone: str | None = Query(None, description="Pickup contact phone"),
    service: DonationService = Depends(get_donation_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Create a new donation."""
    from uuid import UUID

    try:
        priority_enum = DonationPriority(priority)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid priority: {priority}",
        )

    scheduled_pickup = None
    if scheduled_pickup_at:
        try:
            scheduled_pickup = datetime.fromisoformat(scheduled_pickup_at)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid scheduled_pickup_at format (use ISO format)",
            )

    try:
        donation = await service.create_donation(
            organization_id=org_id,
            actor_id=UUID(actor_id) if actor_id else None,
            donation_number=donation_number,
            title=title,
            description=description,
            priority=priority_enum,
            donor_name=donor_name,
            donor_email=donor_email,
            donor_phone=donor_phone,
            donor_organization=donor_organization,
            scheduled_pickup_at=scheduled_pickup,
            pickup_address=pickup_address,
            pickup_contact_name=pickup_contact_name,
            pickup_contact_phone=pickup_contact_phone,
        )
        return {
            "donation_id": str(donation.id),
            "donation_number": donation.donation_number,
            "status": donation.status.value,
            "message": "Donation created successfully",
        }
    except DonationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.get(
    "/{donation_id}",
    summary="Get donation",
    description="Retrieve a donation by ID.",
)
async def get_donation(
    donation_id: UUID,
    service: DonationService = Depends(get_donation_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get donation by ID."""
    donation = await service.get_donation(org_id, donation_id)
    if not donation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donation not found",
        )

    items = []
    for item in donation.items:
        items.append({
            "id": str(item.id),
            "sku": item.sku,
            "name": item.name,
            "category": item.category,
            "unit_of_measure": item.unit_of_measure,
            "quantity_pledged": item.quantity_pledged,
            "quantity_received": item.quantity_received,
            "quantity_verified": item.quantity_verified,
            "condition_notes": item.condition_notes,
            "is_damaged": item.is_damaged,
            "is_expired": item.is_expired,
        })

    return {
        "id": str(donation.id),
        "donation_number": donation.donation_number,
        "title": donation.title,
        "description": donation.description,
        "status": donation.status.value,
        "priority": donation.priority.value,
        "donor_name": donation.donor_name,
        "donor_email": donation.donor_email,
        "donor_phone": donation.donor_phone,
        "donor_organization": donation.donor_organization,
        "scheduled_pickup_at": donation.scheduled_pickup_at.isoformat() if donation.scheduled_pickup_at else None,
        "actual_pickup_at": donation.actual_pickup_at.isoformat() if donation.actual_pickup_at else None,
        "received_at": donation.received_at.isoformat() if donation.received_at else None,
        "verified_at": donation.verified_at.isoformat() if donation.verified_at else None,
        "pickup_address": donation.pickup_address,
        "pickup_contact_name": donation.pickup_contact_name,
        "pickup_contact_phone": donation.pickup_contact_phone,
        "created_by": str(donation.created_by),
        "received_by": str(donation.received_by) if donation.received_by else None,
        "verified_by": str(donation.verified_by) if donation.verified_by else None,
        "items": items,
        "created_at": donation.created_at.isoformat() if donation.created_at else None,
        "updated_at": donation.updated_at.isoformat() if donation.updated_at else None,
    }


@router.get(
    "/",
    summary="List donations",
    description="List donations for the organization with pagination and filters.",
)
async def list_donations(
    pagination: Pagination,
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    service: DonationService = Depends(get_donation_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """List donations for the organization."""
    from app.donations.models import DonationStatus

    status_enum = None
    if status_filter:
        try:
            status_enum = DonationStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    donations, total = await service.list_donations(
        organization_id=org_id,
        status=status_enum,
        limit=pagination.limit,
        offset=pagination.offset,
    )

    return {
        "items": [
            {
                "id": str(d.id),
                "donation_number": d.donation_number,
                "title": d.title,
                "status": d.status.value,
                "priority": d.priority.value,
                "donor_name": d.donor_name,
                "created_at": d.created_at.isoformat() if d.created_at else None,
                "updated_at": d.updated_at.isoformat() if d.updated_at else None,
            }
            for d in donations
        ],
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.patch(
    "/{donation_id}/status",
    status_code=status.HTTP_200_OK,
    summary="Update donation status",
    description="Update donation status.",
)
async def update_donation_status(
    donation_id: UUID,
    status: str = Query(..., description="New status"),
    service: DonationService = Depends(get_donation_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Update donation status."""
    from uuid import UUID

    try:
        status_enum = DonationStatus(status)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status: {status}",
        )

    try:
        donation = await service.update_donation_status(
            organization_id=org_id,
            donation_id=donation_id,
            status=status_enum,
            actor_id=UUID(actor_id) if actor_id else None,
        )
        return {
            "donation_id": str(donation.id),
            "status": donation.status.value,
            "message": f"Donation status updated to {status}",
        }
    except (DonationNotFoundError, InvalidDonationStateError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.post(
    "/{donation_id}/cancel",
    status_code=status.HTTP_200_OK,
    summary="Cancel donation",
    description="Cancel a donation.",
)
async def cancel_donation(
    donation_id: UUID,
    reason: str = Query(..., description="Cancellation reason"),
    service: DonationService = Depends(get_donation_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Cancel a donation."""
    from uuid import UUID

    try:
        donation = await service.cancel_donation(
            organization_id=org_id,
            donation_id=donation_id,
            actor_id=UUID(actor_id) if actor_id else None,
            reason=reason,
        )
        return {
            "donation_id": str(donation.id),
            "status": donation.status.value,
            "message": "Donation cancelled successfully",
        }
    except (DonationNotFoundError, DonationError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


# ═══════════════════════════════════════════════════════════════════════════
# Donation Item Endpoints
# ══════════════════════════════════════════════════════════════════════════

@router.post(
    "/{donation_id}/items",
    status_code=status.HTTP_201_CREATED,
    summary="Add donation item",
    description="Add an item to a donation.",
)
async def add_donation_item(
    donation_id: UUID,
    sku: str = Query(..., description="Item SKU"),
    name: str = Query(..., description="Item name"),
    unit_of_measure: str = Query(..., description="Unit of measure"),
    quantity_pledged: int = Query(..., gt=0, description="Quantity pledged"),
    category: str | None = Query(None, description="Item category"),
    description: str | None = Query(None, description="Item description"),
    item_id: str | None = Query(None, description="Item catalog ID"),
    service: DonationService = Depends(get_donation_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Add an item to a donation."""
    from uuid import UUID

    try:
        item = await service.add_donation_item(
            organization_id=org_id,
            donation_id=donation_id,
            sku=sku,
            name=name,
            unit_of_measure=unit_of_measure,
            quantity_pledged=quantity_pledged,
            category=category,
            description=description,
            item_id=UUID(item_id) if item_id else None,
        )
        return {
            "item_id": str(item.id),
            "message": "Donation item added successfully",
        }
    except (DonationNotFoundError, DonationError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


from pydantic import BaseModel
from typing import List

class ReceiveDonationItem(BaseModel):
    item_id: UUID
    quantity_received: int
    condition_notes: str | None = None
    is_damaged: bool = False
    is_expired: bool = False


class ReceiveDonationRequest(BaseModel):
    items: List[ReceiveDonationItem]


@router.post(
    "/{donation_id}/receive",
    status_code=status.HTTP_200_OK,
    summary="Receive donation items",
    description="Receive and verify donated items, creating inventory batches.",
)
async def receive_donation_items(
    donation_id: UUID,
    request: ReceiveDonationRequest,
    service: DonationService = Depends(get_donation_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: str = Header(None, alias="X-Actor-ID"),
) -> Any:
    """Receive and verify donated items."""
    from uuid import UUID

    try:
        donation = await service.receive_donation_items(
            organization_id=org_id,
            donation_id=donation_id,
            actor_id=UUID(actor_id) if actor_id else None,
            items=[item.model_dump() for item in request.items],
        )
        return {
            "donation_id": str(donation.id),
            "status": donation.status.value,
            "message": "Donation items received and verified",
        }
    except (DonationNotFoundError, DonationError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )