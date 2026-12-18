import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_organization_membership, require_role
from app.auth.models import User
from app.common.enums import DonationStatus
from app.core.database import get_db_session
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.common.pagination import PaginationParams
from app.core.responses import paginated_response, success_response
from app.donations.schemas import (
    DonationCreate,
    DonationHistoryResponse,
    DonationReceive,
    DonationReject,
    DonationResponse,
    DonationSubmit,
    DonationUpdate,
    DonationVerify,
)
from app.donations.service import DonationService

logger = get_logger(__name__)

router = APIRouter()


def get_donation_service(db: AsyncSession = Depends(get_db_session)) -> DonationService:
    return DonationService(db)


@router.post('', response_model=DonationResponse, status_code=status.HTTP_201_CREATED)
async def create_donation(
    donation_data: DonationCreate,
    user: Annotated[User, Depends(require_organization_membership)],
    service: DonationService = Depends(get_donation_service),
) -> DonationResponse:
    """Create a new donation in DRAFT status."""
    if user.current_membership.role not in ('donor', 'operator', 'coordinator', 'org_admin', 'platform_admin'):
        raise ValidationError('Insufficient permissions to create donation')

    items = [item.model_dump() for item in donation_data.items]
    donation = await service.create_donation(
        organization_id=user.current_org_id,
        donor_id=user.id,
        items=items,
        notes=donation_data.notes,
    )
    return DonationResponse.model_validate(donation)


@router.get('', response_model=list[DonationResponse])
async def list_donations(
    user: Annotated[User, Depends(require_organization_membership)],
    service: DonationService = Depends(get_donation_service),
    params: PaginationParams = Depends(),
    status: DonationStatus | None = Query(default=None),
) -> list[DonationResponse]:
    """List donations for the current organization."""
    donations, total = await service.list_donations(
        organization_id=user.current_org_id,
        status=status,
        page=params.page,
        page_size=params.page_size,
    )
    return paginated_response(
        data=[DonationResponse.model_validate(d) for d in donations],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


@router.get('/{donation_id}', response_model=DonationResponse)
async def get_donation(
    donation_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: DonationService = Depends(get_donation_service),
) -> DonationResponse:
    """Get a single donation by ID."""
    donation = await service.get_donation(donation_id, user.current_org_id)
    return DonationResponse.model_validate(donation)


@router.patch('/{donation_id}', response_model=DonationResponse)
async def update_donation(
    donation_id: uuid.UUID,
    donation_data: DonationUpdate,
    user: Annotated[User, Depends(require_organization_membership)],
    service: DonationService = Depends(get_donation_service),
) -> DonationResponse:
    """Update a donation (only in DRAFT status)."""
    donation = await service.get_donation(donation_id, user.current_org_id)

    if donation.status != DonationStatus.DRAFT:
        raise ValidationError(f'Can only update donations in DRAFT status, current: {donation.status}')

    update_data = donation_data.model_dump(exclude_unset=True)
    if 'status' in update_data:
        # Status changes should use specific endpoints
        del update_data['status']

    for field, value in update_data.items():
        setattr(donation, field, value)

    await service.db.flush()
    await service.db.refresh(donation)
    return DonationResponse.model_validate(donation)


@router.post('/{donation_id}/submit', response_model=DonationResponse)
async def submit_donation(
    donation_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: DonationService = Depends(get_donation_service),
) -> DonationResponse:
    """Submit a donation (DRAFT -> SUBMITTED)."""
    donation = await service.submit_donation(donation_id, user.current_org_id, user.id)
    return DonationResponse.model_validate(donation)


@router.post('/{donation_id}/receive', response_model=DonationResponse)
async def receive_donation(
    donation_id: uuid.UUID,
    receive_data: DonationReceive,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: DonationService = Depends(get_donation_service),
) -> DonationResponse:
    """Record physical receipt of donation items (SUBMITTED -> RECEIVED)."""
    donation = await service.receive_donation(
        donation_id,
        user.current_org_id,
        user.id,
        receive_data.items,
    )
    return DonationResponse.model_validate(donation)


@router.post('/{donation_id}/verify', response_model=DonationResponse)
async def verify_donation(
    donation_id: uuid.UUID,
    verify_data: DonationVerify,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: DonationService = Depends(get_donation_service),
) -> DonationResponse:
    """Verify received items (RECEIVED -> PARTIALLY_VERIFIED/VERIFIED/REJECTED)."""
    donation = await service.verify_donation(
        donation_id,
        user.current_org_id,
        user.id,
        verify_data.items,
    )
    return DonationResponse.model_validate(donation)


@router.post('/{donation_id}/reject', response_model=DonationResponse)
async def reject_donation(
    donation_id: uuid.UUID,
    reject_data: DonationReject,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: DonationService = Depends(get_donation_service),
) -> DonationResponse:
    """Reject a donation entirely."""
    donation = await service.reject_donation(
        donation_id,
        user.current_org_id,
        user.id,
        reject_data.reason,
    )
    return DonationResponse.model_validate(donation)


@router.post('/{donation_id}/cancel', response_model=DonationResponse)
async def cancel_donation(
    donation_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: DonationService = Depends(get_donation_service),
) -> DonationResponse:
    """Cancel a donation (only donor or org_admin)."""
    donation = await service.get_donation(donation_id, user.current_org_id)

    # Only donor or org_admin can cancel
    if donation.donor_id != user.id and user.current_membership.role not in ('org_admin', 'platform_admin'):
        raise ValidationError('Only the donor or organization admin can cancel this donation')

    donation = await service.cancel_donation(donation_id, user.current_org_id, user.id)
    return DonationResponse.model_validate(donation)


@router.get('/{donation_id}/history', response_model=list[DonationHistoryResponse])
async def get_donation_history(
    donation_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: DonationService = Depends(get_donation_service),
) -> list[DonationHistoryResponse]:
    """Get status history for a donation."""
    donation = await service.get_donation(donation_id, user.current_org_id)
    # TODO: Implement audit log for status changes
    # For now return basic info from the donation record
    history = []
    if donation.submitted_at:
        history.append(DonationHistoryResponse(
            donation_id=donation.id,
            status='SUBMITTED',
            changed_at=donation.submitted_at,
            changed_by=None,
            notes='Donation submitted',
        ))
    if donation.received_at:
        history.append(DonationHistoryResponse(
            donation_id=donation.id,
            status='RECEIVED',
            changed_at=donation.received_at,
            changed_by=None,
            notes='Physical receipt recorded',
        ))
    if donation.verified_at:
        history.append(DonationHistoryResponse(
            donation_id=donation.id,
            status='VERIFIED',
            changed_at=donation.verified_at,
            changed_by=None,
            notes='Verification completed',
        ))
    return history