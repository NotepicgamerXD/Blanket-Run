import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.models import Location, Organization, User
from app.common.enums import RequestStatus, RequestUrgency
from app.common.models import Item, Unit
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.requests.models import RequestItem, ShelterRequest

logger = get_logger(__name__)


class RequestService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_request(
        self,
        organization_id: uuid.UUID,
        requester_id: uuid.UUID,
        delivery_location_id: uuid.UUID,
        items: list[dict[str, Any]],
        urgency: RequestUrgency = RequestUrgency.MEDIUM,
        required_by: datetime | None = None,
        notes: str | None = None,
    ) -> ShelterRequest:
        # Verify references
        for model, id_val, name in [
            (Organization, organization_id, 'Organization'),
            (User, requester_id, 'Requester'),
            (Location, delivery_location_id, 'Delivery Location'),
        ]:
            obj = await self.db.get(model, id_val)
            if not obj:
                raise NotFoundError(name, id_val)
            if hasattr(obj, 'organization_id') and obj.organization_id != organization_id:
                raise ValidationError(f'{name} does not belong to organization')

        # Verify items exist
        item_ids = [item['item_id'] for item in items]
        unit_ids = [item['unit_id'] for item in items]

        result = await self.db.execute(select(Item).where(Item.id.in_(item_ids)))
        found_items = {i.id: i for i in result.scalars().all()}
        if len(found_items) != len(item_ids):
            missing = set(item_ids) - set(found_items.keys())
            raise NotFoundError('Item', missing.pop())

        result = await self.db.execute(select(Unit).where(Unit.id.in_(unit_ids)))
        found_units = {u.id: u for u in result.scalars().all()}
        if len(found_units) != len(unit_ids):
            missing = set(unit_ids) - set(found_units.keys())
            raise NotFoundError('Unit', missing.pop())

        request = ShelterRequest(
            organization_id=organization_id,
            requester_id=requester_id,
            delivery_location_id=delivery_location_id,
            urgency=urgency,
            required_by=required_by,
            notes=notes,
            status=RequestStatus.DRAFT,
        )
        self.db.add(request)
        await self.db.flush()

        for item_data in items:
            request_item = RequestItem(
                request_id=request.id,
                item_id=item_data['item_id'],
                unit_id=item_data['unit_id'],
                requested_quantity=item_data['requested_quantity'],
                notes=item_data.get('notes'),
            )
            self.db.add(request_item)

        await self.db.flush()
        await self.db.refresh(request)
        logger.info('request_created', request_id=str(request.id), org_id=str(organization_id))
        return request

    async def get_request(self, request_id: uuid.UUID, organization_id: uuid.UUID) -> ShelterRequest:
        result = await self.db.execute(
            select(ShelterRequest)
            .options(
                selectinload(ShelterRequest.items).selectinload(RequestItem.item),
                selectinload(ShelterRequest.items).selectinload(RequestItem.unit),
                selectinload(ShelterRequest.delivery_location),
            )
            .where(ShelterRequest.id == request_id, ShelterRequest.organization_id == organization_id)
        )
        request = result.scalar_one_or_none()
        if not request:
            raise NotFoundError('ShelterRequest', request_id)
        return request

    async def list_requests(
        self,
        organization_id: uuid.UUID,
        status: RequestStatus | None = None,
        urgency: RequestUrgency | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ShelterRequest], int]:
        query = select(ShelterRequest).where(ShelterRequest.organization_id == organization_id)

        if status:
            query = query.where(ShelterRequest.status == status)
        if urgency:
            query = query.where(ShelterRequest.urgency == urgency)

        # Count total
        count_query = select(func.count(ShelterRequest.id)).where(ShelterRequest.organization_id == organization_id)
        if status:
            count_query = count_query.where(ShelterRequest.status == status)
        if urgency:
            count_query = count_query.where(ShelterRequest.urgency == urgency)

        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        query = query.order_by(ShelterRequest.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(query)
        requests = result.scalars().all()

        return list(requests), total

    async def update_request(
        self,
        request_id: uuid.UUID,
        organization_id: uuid.UUID,
        update_data: dict[str, Any],
    ) -> ShelterRequest:
        request = await self.get_request(request_id, organization_id)

        if not request.can_be_edited:
            raise ValidationError(f'Cannot edit request in {request.status} status')

        for field, value in update_data.items():
            if field == 'items':
                # Handle items update separately
                continue
            setattr(request, field, value)

        # Handle items if provided
        if 'items' in update_data:
            await self._update_request_items(request, update_data['items'])

        await self.db.flush()
        await self.db.refresh(request)
        return request

    async def _update_request_items(self, request: ShelterRequest, items_data: list[dict[str, Any]]) -> None:
        # For simplicity, delete existing items and recreate
        # In production, you might want more sophisticated diff logic
        for item in request.items:
            await self.db.delete(item)

        for item_data in items_data:
            request_item = RequestItem(
                request_id=request.id,
                item_id=item_data['item_id'],
                unit_id=item_data['unit_id'],
                requested_quantity=item_data['requested_quantity'],
                notes=item_data.get('notes'),
            )
            self.db.add(request_item)

    async def submit_request(self, request_id: uuid.UUID, organization_id: uuid.UUID, user_id: uuid.UUID) -> ShelterRequest:
        request = await self.get_request(request_id, organization_id)

        if request.status != RequestStatus.DRAFT:
            raise ValidationError(f'Can only submit requests in DRAFT status, current: {request.status}')

        if not request.items:
            raise ValidationError('Cannot submit request without items')

        request.status = RequestStatus.SUBMITTED
        request.submitted_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(request)

        logger.info('request_submitted', request_id=str(request_id), user_id=str(user_id))
        return request

    async def review_request(
        self,
        request_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
        new_status: RequestStatus,
        notes: str | None = None,
    ) -> ShelterRequest:
        if new_status not in (RequestStatus.APPROVED, RequestStatus.REJECTED):
            raise ValidationError('Review can only set status to APPROVED or REJECTED')

        request = await self.get_request(request_id, organization_id)

        if request.status not in (RequestStatus.SUBMITTED, RequestStatus.UNDER_REVIEW):
            raise ValidationError(f'Can only review requests in SUBMITTED or UNDER_REVIEW status, current: {request.status}')

        request.status = new_status
        request.reviewed_at = datetime.now(timezone.utc)

        if new_status == RequestStatus.APPROVED:
            request.approved_at = datetime.now(timezone.utc)
        elif new_status == RequestStatus.REJECTED:
            request.cancelled_at = datetime.now(timezone.utc)

        if notes:
            request.notes = (request.notes or '') + f'\n\nReview notes: {notes}'

        await self.db.flush()
        await self.db.refresh(request)

        logger.info('request_reviewed', request_id=str(request_id), status=new_status.value, user_id=str(user_id))
        return request

    async def cancel_request(
        self,
        request_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
        reason: str,
    ) -> ShelterRequest:
        request = await self.get_request(request_id, organization_id)

        if request.status in (RequestStatus.FULFILLED, RequestStatus.REJECTED, RequestStatus.CANCELLED):
            raise ValidationError(f'Cannot cancel request in {request.status} status')

        # Only requester or org_admin can cancel
        # This check is done in the router

        request.status = RequestStatus.CANCELLED
        request.cancelled_at = datetime.now(timezone.utc)
        request.notes = (request.notes or '') + f'\n\nCancellation reason: {reason}'

        await self.db.flush()
        await self.db.refresh(request)

        logger.info('request_cancelled', request_id=str(request_id), user_id=str(user_id))
        return request

    async def update_allocation(
        self,
        request_id: uuid.UUID,
        organization_id: uuid.UUID,
        item_allocations: list[dict[str, Any]],
    ) -> ShelterRequest:
        """Update allocated quantities for request items (called during allocation approval)."""
        request = await self.get_request(request_id, organization_id)

        if request.status not in (RequestStatus.APPROVED, RequestStatus.PARTIALLY_ALLOCATED, RequestStatus.FULLY_ALLOCATED):
            raise ValidationError(f'Can only update allocation for APPROVED/PARTIALLY_ALLOCATED/FULLY_ALLOCATED requests, current: {request.status}')

        all_fully_allocated = True
        any_allocated = False

        for alloc_data in item_allocations:
            request_item = await self.db.get(RequestItem, alloc_data['request_item_id'])
            if not request_item or request_item.request_id != request_id:
                raise NotFoundError('RequestItem', alloc_data['request_item_id'])

            allocated_qty = alloc_data['allocated_quantity']
            if allocated_qty < 0 or allocated_qty > request_item.requested_quantity:
                raise ValidationError(f'Allocated quantity {allocated_qty} must be between 0 and requested {request_item.requested_quantity}')

            if allocated_qty > 0:
                any_allocated = True
            if allocated_qty < request_item.requested_quantity:
                all_fully_allocated = False

            request_item.allocated_quantity = allocated_qty

        if all_fully_allocated and any_allocated:
            request.status = RequestStatus.FULLY_ALLOCATED
        elif any_allocated:
            request.status = RequestStatus.PARTIALLY_ALLOCATED

        await self.db.flush()
        await self.db.refresh(request)
        return request

    async def update_fulfillment(
        self,
        request_id: uuid.UUID,
        organization_id: uuid.UUID,
        item_fulfillments: list[dict[str, Any]],
    ) -> ShelterRequest:
        """Update fulfilled quantities for request items (called during delivery)."""
        request = await self.get_request(request_id, organization_id)

        if request.status not in (RequestStatus.PARTIALLY_ALLOCATED, RequestStatus.FULLY_ALLOCATED, RequestStatus.PARTIALLY_FULFILLED):
            raise ValidationError(f'Can only update fulfillment for allocated requests, current: {request.status}')

        all_fully_fulfilled = True
        any_fulfilled = False

        for fulfill_data in item_fulfillments:
            request_item = await self.db.get(RequestItem, fulfill_data['request_item_id'])
            if not request_item or request_item.request_id != request_id:
                raise NotFoundError('RequestItem', fulfill_data['request_item_id'])

            fulfilled_qty = fulfill_data['fulfilled_quantity']
            if fulfilled_qty < 0 or fulfilled_qty > request_item.allocated_quantity:
                raise ValidationError(f'Fulfilled quantity {fulfilled_qty} must be between 0 and allocated {request_item.allocated_quantity}')

            if fulfilled_qty > 0:
                any_fulfilled = True
            if fulfilled_qty < request_item.allocated_quantity:
                all_fully_fulfilled = False

            request_item.fulfilled_quantity = fulfilled_qty

        if all_fully_fulfilled and any_fulfilled:
            request.status = RequestStatus.FULFILLED
            request.fulfilled_at = datetime.now(timezone.utc)
        elif any_fulfilled:
            request.status = RequestStatus.PARTIALLY_FULFILLED

        await self.db.flush()
        await self.db.refresh(request)
        return request

    async def get_history(self, request_id: uuid.UUID, organization_id: uuid.UUID) -> list[dict[str, Any]]:
        """Get status history for a request."""
        request = await self.get_request(request_id, organization_id)
        
        history = []
        if request.submitted_at:
            history.append({
                'request_id': request.id,
                'status': 'SUBMITTED',
                'changed_at': request.submitted_at,
                'changed_by': request.requester_id,
                'notes': 'Request submitted',
            })
        if request.reviewed_at:
            history.append({
                'request_id': request.id,
                'status': request.status,
                'changed_at': request.reviewed_at,
                'changed_by': None,
                'notes': f'Request reviewed - {request.status}',
            })
        if request.approved_at:
            history.append({
                'request_id': request.id,
                'status': 'APPROVED',
                'changed_at': request.approved_at,
                'changed_by': None,
                'notes': 'Request approved',
            })
        if request.fulfilled_at:
            history.append({
                'request_id': request.id,
                'status': 'FULFILLED',
                'changed_at': request.fulfilled_at,
                'changed_by': None,
                'notes': 'Request fulfilled',
            })
        if request.cancelled_at:
            history.append({
                'request_id': request.id,
                'status': 'CANCELLED',
                'changed_at': request.cancelled_at,
                'changed_by': None,
                'notes': 'Request cancelled',
            })
        
        return sorted(history, key=lambda x: x['changed_at'])

    async def get_allocation_summary(self, request_id: uuid.UUID, organization_id: uuid.UUID) -> dict[str, Any]:
        request = await self.get_request(request_id, organization_id)
        
        total_items = len(request.items)
        fully_allocated = sum(1 for i in request.items if i.is_fully_allocated)
        partially_allocated = sum(1 for i in request.items if i.allocated_quantity > 0 and not i.is_fully_allocated)
        unallocated = sum(1 for i in request.items if i.allocated_quantity == 0)
        total_requested = sum(i.requested_quantity for i in request.items)
        total_allocated = sum(i.allocated_quantity for i in request.items)
        
        return {
            'request_id': request.id,
            'total_items': total_items,
            'fully_allocated_items': fully_allocated,
            'partially_allocated_items': partially_allocated,
            'unallocated_items': unallocated,
            'total_requested': total_requested,
            'total_allocated': total_allocated,
            'allocation_percentage': (total_allocated / total_requested * 100) if total_requested > 0 else 0,
        }