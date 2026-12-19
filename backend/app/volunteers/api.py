"""Volunteer API endpoints."""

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
from app.volunteers.models import (
    VolunteerActivateRequest,
    VolunteerCreateRequest,
    VolunteerDeactivateRequest,
    VolunteerListResponse,
    VolunteerSuspendRequest,
    VolunteerUpdateRequest,
)
from app.volunteers.service import (
    VolunteerService,
    VolunteerError,
    VolunteerNotFoundError,
    InvalidVolunteerTransitionError,
    VolunteerEligibilityError,
    IdempotencyConflictError,
)

router = APIRouter(prefix="/volunteers", tags=["volunteers"])


# Dependency injection
async def get_volunteer_service(
    session: AsyncSession = Depends(DatabaseSession),
) -> VolunteerService:
    """Get volunteer service."""
    return VolunteerService(session=session)


def get_actor_id(actor_id: str = Header(None, alias="X-Actor-ID")) -> UUID:
    """Extract actor ID from header (in production, from validated JWT)."""
    if actor_id:
        return UUID(actor_id)
    # Default system actor for testing
    return UUID("00000000-0000-0000-0000-000000000000")


# ═════════════════════════════════════════════════════════════════════════
# Volunteer Profile Endpoints
# ════════════════════════════════════════════════════════════════════════

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Create volunteer profile",
    description="Create a new volunteer profile linked to a Rudra user.",
)
async def create_volunteer(
    request: VolunteerCreateRequest,
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Create a new volunteer profile."""
    try:
        volunteer = await service.create_volunteer(
            organization_id=org_id,
            actor_id=actor_id,
            user_id=request.user_id,
            full_name=request.full_name,
            phone=request.phone,
            email=request.email,
            service_area=request.service_area,
            latitude=request.latitude,
            longitude=request.longitude,
            max_distance_km=request.max_distance_km,
            skills=request.skills,
            certifications=request.certifications,
            languages=request.languages,
            availability_windows=request.availability_windows,
            has_vehicle=request.has_vehicle,
            vehicle_type=request.vehicle_type,
            vehicle_capacity_kg=request.vehicle_capacity_kg,
            emergency_contact_name=request.emergency_contact_name,
            emergency_contact_phone=request.emergency_contact_phone,
            meta=request.meta,
        )
        return {
            "volunteer_id": str(volunteer.id),
            "status": volunteer.status.value,
            "message": "Volunteer profile created successfully",
        }
    except VolunteerError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.get(
    "/{volunteer_id}",
    summary="Get volunteer profile",
    description="Retrieve a volunteer profile by ID.",
)
async def get_volunteer(
    volunteer_id: UUID,
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get volunteer profile by ID."""
    volunteer = await service.get_volunteer(volunteer_id)
    if not volunteer or volunteer.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Volunteer not found",
        )

    history = await service.get_volunteer_history(volunteer_id)

    return {
        "id": str(volunteer.id),
        "user_id": str(volunteer.user_id),
        "organization_id": str(volunteer.organization_id),
        "full_name": volunteer.full_name,
        "phone": volunteer.phone,
        "email": volunteer.email,
        "status": volunteer.status.value,
        "is_available": volunteer.is_available,
        "availability_notes": volunteer.availability_notes,
        "service_area": volunteer.service_area,
        "latitude": volunteer.latitude,
        "longitude": volunteer.longitude,
        "max_distance_km": volunteer.max_distance_km,
        "skills": volunteer.skills,
        "certifications": volunteer.certifications,
        "languages": volunteer.languages,
        "availability_windows": volunteer.availability_windows,
        "has_vehicle": volunteer.has_vehicle,
        "vehicle_type": volunteer.vehicle_type,
        "vehicle_capacity_kg": volunteer.vehicle_capacity_kg,
        "emergency_contact_name": volunteer.emergency_contact_name,
        "emergency_contact_phone": volunteer.emergency_contact_phone,
        "activated_at": volunteer.activated_at.isoformat() if volunteer.activated_at else None,
        "activated_by": str(volunteer.activated_by) if volunteer.activated_by else None,
        "deactivated_at": volunteer.deactivated_at.isoformat() if volunteer.deactivated_at else None,
        "deactivated_by": str(volunteer.deactivated_by) if volunteer.deactivated_by else None,
        "deactivation_reason": volunteer.deactivation_reason,
        "meta": volunteer.meta,
        "created_at": volunteer.created_at.isoformat() if volunteer.created_at else None,
        "updated_at": volunteer.updated_at.isoformat() if volunteer.updated_at else None,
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


@router.patch(
    "/{volunteer_id}",
    summary="Update volunteer profile",
    description="Update volunteer profile information.",
)
async def update_volunteer(
    volunteer_id: UUID,
    request: VolunteerUpdateRequest,
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Update volunteer profile."""
    try:
        volunteer = await service.update_volunteer(
            volunteer_id=volunteer_id,
            actor_id=actor_id,
            full_name=request.full_name,
            phone=request.phone,
            email=request.email,
            is_available=request.is_available,
            availability_notes=request.availability_notes,
            service_area=request.service_area,
            latitude=request.latitude,
            longitude=request.longitude,
            max_distance_km=request.max_distance_km,
            skills=request.skills,
            certifications=request.certifications,
            languages=request.languages,
            availability_windows=request.availability_windows,
            has_vehicle=request.has_vehicle,
            vehicle_type=request.vehicle_type,
            vehicle_capacity_kg=request.vehicle_capacity_kg,
            emergency_contact_name=request.emergency_contact_name,
            emergency_contact_phone=request.emergency_contact_phone,
            meta=request.meta,
        )
        return {
            "volunteer_id": str(volunteer.id),
            "message": "Volunteer profile updated successfully",
        }
    except VolunteerNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except VolunteerError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


@router.get(
    "/",
    summary="List volunteers",
    description="List volunteers for the organization with pagination and filters.",
)
async def list_volunteers(
    pagination: Pagination,
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    is_available: bool | None = Query(None, description="Filter by availability"),
    service_area: str | None = Query(None, description="Filter by service area"),
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """List volunteers for the organization."""
    from app.volunteers.models import VolunteerStatus

    status_enum = None
    if status_filter:
        try:
            status_enum = VolunteerStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    volunteers, total = await service.list_volunteers(
        organization_id=org_id,
        status=status_enum,
        is_available=is_available,
        service_area=service_area,
        limit=pagination.limit,
        offset=pagination.offset,
    )

    return {
        "items": [
            {
                "id": str(v.id),
                "user_id": str(v.user_id),
                "organization_id": str(v.organization_id),
                "full_name": v.full_name,
                "status": v.status.value,
                "is_available": v.is_available,
                "service_area": v.service_area,
                "created_at": v.created_at.isoformat() if v.created_at else None,
                "updated_at": v.updated_at.isoformat() if v.updated_at else None,
            }
            for v in volunteers
        ],
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


# ═════════════════════════════════════════════════════════════════════════
# Activation / Deactivation
# ════════════════════════════════════════════════════════════════════════

@router.post(
    "/{volunteer_id}/activate",
    status_code=status.HTTP_200_OK,
    summary="Activate volunteer",
    description="Activate a pending volunteer (PENDING -> ACTIVE).",
)
async def activate_volunteer(
    volunteer_id: UUID,
    request: VolunteerActivateRequest = None,
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Activate a volunteer."""
    try:
        volunteer = await service.activate_volunteer(
            volunteer_id=volunteer_id,
            actor_id=actor_id,
            idempotency_key=request.idempotency_key if request else idempotency_key,
        )
        return {
            "volunteer_id": str(volunteer.id),
            "status": volunteer.status.value,
            "activated_at": volunteer.activated_at.isoformat() if volunteer.activated_at else None,
            "message": "Volunteer activated successfully",
        }
    except VolunteerNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except InvalidVolunteerTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except VolunteerError as e:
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
    "/{volunteer_id}/deactivate",
    status_code=status.HTTP_200_OK,
    summary="Deactivate volunteer",
    description="Deactivate an active/inactive/suspended volunteer (-> DEACTIVATED).",
)
async def deactivate_volunteer(
    volunteer_id: UUID,
    request: VolunteerDeactivateRequest,
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Deactivate a volunteer."""
    try:
        volunteer = await service.deactivate_volunteer(
            volunteer_id=volunteer_id,
            actor_id=actor_id,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "volunteer_id": str(volunteer.id),
            "status": volunteer.status.value,
            "deactivated_at": volunteer.deactivated_at.isoformat() if volunteer.deactivated_at else None,
            "deactivation_reason": volunteer.deactivation_reason,
            "message": "Volunteer deactivated successfully",
        }
    except VolunteerNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except InvalidVolunteerTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except VolunteerError as e:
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
    "/{volunteer_id}/suspend",
    status_code=status.HTTP_200_OK,
    summary="Suspend volunteer",
    description="Suspend an active volunteer (ACTIVE -> SUSPENDED).",
)
async def suspend_volunteer(
    volunteer_id: UUID,
    request: VolunteerSuspendRequest,
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Suspend a volunteer."""
    try:
        volunteer = await service.suspend_volunteer(
            volunteer_id=volunteer_id,
            actor_id=actor_id,
            reason=request.reason,
            idempotency_key=request.idempotency_key or idempotency_key,
        )
        return {
            "volunteer_id": str(volunteer.id),
            "status": volunteer.status.value,
            "message": "Volunteer suspended successfully",
        }
    except VolunteerNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except InvalidVolunteerTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )
    except VolunteerError as e:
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
    "/{volunteer_id}/availability",
    status_code=status.HTTP_200_OK,
    summary="Set volunteer availability",
    description="Set volunteer availability (ACTIVE volunteers only).",
)
async def set_availability(
    volunteer_id: UUID,
    is_available: bool = Query(..., description="Whether volunteer is available"),
    notes: str | None = Query(None, description="Optional availability notes"),
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
    actor_id: UUID = Depends(get_actor_id),
) -> Any:
    """Set volunteer availability."""
    try:
        volunteer = await service.set_availability(
            volunteer_id=volunteer_id,
            actor_id=actor_id,
            is_available=is_available,
            notes=notes,
        )
        return {
            "volunteer_id": str(volunteer.id),
            "is_available": volunteer.is_available,
            "availability_notes": volunteer.availability_notes,
            "message": "Availability updated successfully",
        }
    except VolunteerNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.message,
        )
    except VolunteerError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message,
        )


# ═════════════════════════════════════════════════════════════════════════
# Eligibility
# ════════════════════════════════════════════════════════════════════════

@router.get(
    "/{volunteer_id}/eligibility",
    summary="Check volunteer eligibility",
    description="Check if a volunteer is eligible for a delivery task.",
)
async def check_eligibility(
    volunteer_id: UUID,
    task_quantity: int = Query(0, ge=0, description="Task quantity"),
    required_skills: str | None = Query(None, description="Comma-separated required skills"),
    required_certifications: str | None = Query(None, description="Comma-separated required certifications"),
    delivery_distance_km: float | None = Query(None, ge=0, description="Delivery distance in km"),
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Check volunteer eligibility for a task."""
    skills = [s.strip() for s in required_skills.split(",")] if required_skills else None
    certs = [c.strip() for c in required_certifications.split(",")] if required_certifications else None

    result = await service.check_eligibility(
        volunteer_id=volunteer_id,
        task_quantity=task_quantity,
        required_skills=skills,
        required_certifications=certs,
        delivery_distance_km=delivery_distance_km,
    )

    return result


@router.get(
    "/eligible",
    summary="Find eligible volunteers",
    description="Find volunteers eligible for a delivery task.",
)
async def find_eligible_volunteers(
    task_quantity: int = Query(0, ge=0, description="Task quantity"),
    required_skills: str | None = Query(None, description="Comma-separated required skills"),
    required_certifications: str | None = Query(None, description="Comma-separated required certifications"),
    delivery_distance_km: float | None = Query(None, ge=0, description="Delivery distance in km"),
    limit: int = Query(20, ge=1, le=100, description="Maximum results"),
    service: VolunteerService = Depends(get_volunteer_service),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Find volunteers eligible for a task."""
    skills = [s.strip() for s in required_skills.split(",")] if required_skills else None
    certs = [c.strip() for c in required_certifications.split(",")] if required_certifications else None

    eligible = await service.find_eligible_volunteers(
        organization_id=org_id,
        task_quantity=task_quantity,
        required_skills=skills,
        required_certifications=certs,
        delivery_distance_km=delivery_distance_km,
        limit=limit,
    )

    return {
        "eligible_volunteers": eligible,
        "count": len(eligible),
    }