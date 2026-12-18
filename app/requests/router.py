import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_organization_membership, require_role
from app.auth.models import User
from app.common.enums import RequestStatus, RequestUrgency
from app.core.database import get_db_session
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.common.pagination import PaginationParams
from app.core.responses import paginated_response, success_response
from app.requests.schemas import (
    AllocationSummaryResponse,
    RequestItemAllocationUpdate,
    RequestItemFulfillmentUpdate,
    RequestItemResponse,
    ShelterRequestCancel,
    ShelterRequestCreate,
    ShelterRequestHistoryResponse,
    ShelterRequestResponse,
    ShelterRequestReview,
    ShelterRequestSubmit,
    ShelterRequestUpdate,
)
from app.requests.service import RequestService

logger = get_logger(__name__)

router = APIRouter(prefix='/requests', tags=['requests'])


def get_request_service(db: AsyncSession = Depends(get_db_session)) -> RequestService:
    return RequestService(db)


@router.post('', response_model=ShelterRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_request(
    request_data: ShelterRequestCreate,
    user: Annotated[User, Depends(require_role('coordinator', 'org_admin', 'platform_admin'))],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> ShelterRequestResponse:
    """Create a new shelter request (coordinator+)."""
    items = [item.model_dump() for item in request_data.items]
    request = await service.create_request(
        organization_id=user.current_org_id,
        requester_id=user.id,
        delivery_location_id=request_data.delivery_location_id,
        items=items,
        urgency=RequestUrgency(request_data.urgency),
        required_by=request_data.required_by,
        notes=request_data.notes,
    )
    return ShelterRequestResponse.model_validate(request)


@router.get('', response_model=list[ShelterRequestResponse])
async def list_requests(
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[RequestService, Depends(get_request_service)],
    params: Annotated[PaginationParams, Depends()],
    status: Annotated[RequestStatus | None, Query()] = None,
    urgency: Annotated[RequestUrgency | None, Query()] = None,
) -> list[ShelterRequestResponse]:
    """List shelter requests with filters."""
    requests, total = await service.list_requests(
        organization_id=user.current_org_id,
        status=status,
        urgency=urgency,
        page=params.page,
        page_size=params.page_size,
    )
    return paginated_response(
        data=[ShelterRequestResponse.model_validate(r) for r in requests],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


@router.get('/{request_id}', response_model=ShelterRequestResponse)
async def get_request(
    request_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> ShelterRequestResponse:
    """Get a single shelter request."""
    request = await service.get_request(request_id, user.current_org_id)
    return ShelterRequestResponse.model_validate(request)


@router.patch('/{request_id}', response_model=ShelterRequestResponse)
async def update_request(
    request_id: uuid.UUID,
    request_data: ShelterRequestUpdate,
    user: Annotated[User, Depends(require_role('coordinator', 'org_admin', 'platform_admin'))],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> ShelterRequestResponse:
    """Update a shelter request (only in DRAFT/SUBMITTED)."""
    update_data = request_data.model_dump(exclude_unset=True)
    if 'status' in update_data:
        # Status changes should use specific endpoints
        del update_data['status']

    request = await service.update_request(request_id, user.current_org_id, update_data)
    return ShelterRequestResponse.model_validate(request)


@router.post('/{request_id}/submit', response_model=ShelterRequestResponse)
async def submit_request(
    request_id: uuid.UUID,
    user: Annotated[User, Depends(require_role('coordinator', 'org_admin', 'platform_admin'))],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> ShelterRequestResponse:
    """Submit a request (DRAFT -> SUBMITTED)."""
    request = await service.submit_request(request_id, user.current_org_id, user.id)
    return ShelterRequestResponse.model_validate(request)


@router.post('/{request_id}/review', response_model=ShelterRequestResponse)
async def review_request(
    request_id: uuid.UUID,
    review_data: ShelterRequestReview,
    user: Annotated[User, Depends(require_role('org_admin', 'platform_admin'))],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> ShelterRequestResponse:
    """Review a request (SUBMITTED/UNDER_REVIEW -> APPROVED/REJECTED)."""
    request = await service.review_request(
        request_id,
        user.current_org_id,
        user.id,
        RequestStatus(review_data.status),
        review_data.notes,
    )
    return ShelterRequestResponse.model_validate(request)


@router.post('/{request_id}/cancel', response_model=ShelterRequestResponse)
async def cancel_request(
    request_id: uuid.UUID,
    cancel_data: ShelterRequestCancel,
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> ShelterRequestResponse:
    """Cancel a request (requester or org_admin)."""
    request = await service.get_request(request_id, user.current_org_id)

    if request.requester_id != user.id and user.current_membership.role not in ('org_admin', 'platform_admin'):
        raise ValidationError('Only the requester or organization admin can cancel this request')

    request = await service.cancel_request(request_id, user.current_org_id, user.id, cancel_data.reason)
    return ShelterRequestResponse.model_validate(request)


@router.get('/{request_id}/history', response_model=list[ShelterRequestHistoryResponse])
async def get_request_history(
    request_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> list[ShelterRequestHistoryResponse]:
    """Get status history for a request."""
    history = await service.get_history(request_id, user.current_org_id)
    return [ShelterRequestHistoryResponse(**h) for h in history]


@router.get('/{request_id}/allocation-summary', response_model=AllocationSummaryResponse)
async def get_allocation_summary(
    request_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> AllocationSummaryResponse:
    """Get allocation summary for a request."""
    summary = await service.get_allocation_summary(request_id, user.current_org_id)
    return AllocationSummaryResponse(**summary)


# Internal endpoints for allocation/fulfillment updates
@router.post('/{request_id}/allocation', response_model=ShelterRequestResponse)
async def update_allocation(
    request_id: uuid.UUID,
    allocations: list[RequestItemAllocationUpdate],
    user: Annotated[User, Depends(require_role('org_admin', 'platform_admin'))],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> ShelterRequestResponse:
    """Update allocated quantities for request items (org_admin+)."""
    # This endpoint is used when an allocation plan is approved
    # The actual request_item_ids need to be passed
    # For now, this is a placeholder - real implementation would be in allocation module
    raise NotImplementedError('Use allocation module for this operation')


@router.post('/{request_id}/fulfillment', response_model=ShelterRequestResponse)
async def update_fulfillment(
    request_id: uuid.UUID,
    fulfillments: list[RequestItemFulfillmentUpdate],
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[RequestService, Depends(get_request_service)],
) -> ShelterRequestResponse:
    """Update fulfilled quantities for request items (operator+)."""
    # This endpoint is used when delivery is completed
    # The actual request_item_ids need to be passed
    raise NotImplementedError('Use delivery module for this operation')