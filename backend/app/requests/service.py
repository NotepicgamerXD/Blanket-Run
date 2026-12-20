"""Request service - Request management and fulfillment tracking."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Sequence
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.models import coerce_item_category, coerce_unit_of_measure
from app.requests.models import (
    Request,
    RequestStatus,
    RequestPriority,
    RequestItem,
)
from app.shared.contracts import (
    RequestProtocol,
    RequestItemProtocol,
    RequestRepository,
)


class RequestError(Exception):
    """Base request error."""

    def __init__(self, message: str, code: str = "REQUEST_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message)


class RequestNotFoundError(RequestError):
    """Request not found."""

    def __init__(self, request_id: UUID):
        super().__init__(
            f"Request {request_id} not found",
            "REQUEST_NOT_FOUND",
            {"request_id": str(request_id)},
        )


class RequestItemNotFoundError(RequestError):
    """Request item not found."""

    def __init__(self, item_id: UUID):
        super().__init__(
            f"Request item {item_id} not found",
            "ITEM_NOT_FOUND",
            {"item_id": str(item_id)},
        )


class InvalidRequestStateError(RequestError):
    """Invalid request state for operation."""

    def __init__(self, request_id: UUID, current_status: str, required_status: str):
        super().__init__(
            f"Request {request_id} is in {current_status} state, required: {required_status}",
            "INVALID_REQUEST_STATE",
            {"request_id": str(request_id), "current_status": current_status, "required_status": required_status},
        )


class RequestService(RequestRepository):
    """Service for managing requests and request items."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # ═══════════════════════════════════════════════════════════════════════
    # Request Management
    # ═══════════════════════════════════════════════════════════════════════

    async def create_request(
        self,
        organization_id: UUID,
        actor_id: UUID,
        request_number: str,
        title: str,
        description: str | None = None,
        priority: RequestPriority = RequestPriority.NORMAL,
        needed_by: date | None = None,
        delivery_address: str | None = None,
        delivery_instructions: str | None = None,
        contact_name: str | None = None,
        contact_phone: str | None = None,
        contact_email: str | None = None,
        meta: dict | None = None,
    ) -> Request:
        """Create a new request."""
        # Check if request number already exists
        stmt = select(Request).where(Request.request_number == request_number)
        result = await self.session.execute(stmt)
        if result.scalar_one_or_none():
            raise RequestError(
                f"Request number {request_number} already exists",
                "DUPLICATE_REQUEST_NUMBER",
                {"request_number": request_number},
            )

        request = Request(
            organization_id=organization_id,
            request_number=request_number,
            title=title,
            description=description,
            priority=priority,
            needed_by=needed_by,
            delivery_address=delivery_address,
            delivery_instructions=delivery_instructions,
            contact_name=contact_name,
            contact_phone=contact_phone,
            contact_email=contact_email,
            created_by=actor_id,
            meta=meta or {},
        )

        self.session.add(request)
        await self.session.commit()
        await self.session.refresh(request)
        return request

    async def get_request(self, organization_id: UUID, request_id: UUID) -> Request | None:
        """Get a request by ID within an organization."""
        stmt = (
            select(Request)
            .options(selectinload(Request.items))
            .where(
                Request.id == request_id,
                Request.organization_id == organization_id,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_request(
        self,
        organization_id: UUID,
        request_id: UUID,
        title: str | None = None,
        description: str | None = None,
        priority: RequestPriority | None = None,
        needed_by: date | None = None,
        delivery_address: str | None = None,
        delivery_instructions: str | None = None,
        contact_name: str | None = None,
        contact_phone: str | None = None,
        contact_email: str | None = None,
        meta: dict | None = None,
    ) -> Request:
        """Update request metadata."""
        request = await self.get_request(organization_id, request_id)
        if not request:
            raise RequestNotFoundError(request_id)

        if title is not None:
            request.title = title
        if description is not None:
            request.description = description
        if priority is not None:
            request.priority = priority
        if needed_by is not None:
            request.needed_by = needed_by
        if delivery_address is not None:
            request.delivery_address = delivery_address
        if delivery_instructions is not None:
            request.delivery_instructions = delivery_instructions
        if contact_name is not None:
            request.contact_name = contact_name
        if contact_phone is not None:
            request.contact_phone = contact_phone
        if contact_email is not None:
            request.contact_email = contact_email
        if meta is not None:
            request.meta = meta

        request.updated_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(request)
        return request

    async def submit_request(
        self,
        organization_id: UUID,
        request_id: UUID,
        actor_id: UUID,
    ) -> Request:
        """Submit a draft request for processing."""
        stmt = select(Request).where(
            Request.id == request_id,
            Request.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        request = result.scalar_one_or_none()

        if not request:
            raise RequestNotFoundError(request_id)

        if request.status != RequestStatus.DRAFT:
            raise RequestError(
                f"Request must be in DRAFT state to submit, current: {request.status.value}",
                "INVALID_STATE",
                {"current_status": request.status.value},
            )

        request.status = RequestStatus.SUBMITTED
        request.updated_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(request)
        return request

    async def approve_request(
        self,
        organization_id: UUID,
        request_id: UUID,
        actor_id: UUID,
    ) -> Request:
        """Approve a submitted request."""
        stmt = select(Request).where(
            Request.id == request_id,
            Request.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        request = result.scalar_one_or_none()

        if not request:
            raise RequestNotFoundError(request_id)

        if request.status != RequestStatus.SUBMITTED:
            raise RequestError(
                f"Request must be in SUBMITTED state to approve, current: {request.status.value}",
                "INVALID_STATE",
                {"current_status": request.status.value},
            )

        request.status = RequestStatus.APPROVED
        request.approved_by = actor_id
        request.approved_at = datetime.utcnow()
        request.updated_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(request)
        return request

    async def cancel_request(
        self,
        organization_id: UUID,
        request_id: UUID,
        actor_id: UUID,
        reason: str,
    ) -> Request:
        """Cancel a request."""
        if not reason or not reason.strip():
            raise RequestError("Cancellation reason is required", "CANCELLATION_REASON_REQUIRED")

        stmt = select(Request).where(
            Request.id == request_id,
            Request.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        request = result.scalar_one_or_none()

        if not request:
            raise RequestNotFoundError(request_id)

        if request.status in (RequestStatus.FULFILLED, RequestStatus.CANCELLED, RequestStatus.EXPIRED):
            raise RequestError(
                f"Cannot cancel request in {request.status.value} state",
                "INVALID_STATE",
                {"current_status": request.status.value},
            )

        request.status = RequestStatus.CANCELLED
        request.updated_at = datetime.utcnow()
        request.meta = {**(request.meta or {}), "cancellation_reason": reason, "cancelled_by": str(actor_id)}
        await self.session.commit()
        await self.session.refresh(request)
        return request

    # ═══════════════════════════════════════════════════════════════════════
    # Request Item Management
    # ═══════════════════════════════════════════════════════════════════════

    async def add_item(
        self,
        organization_id: UUID,
        request_id: UUID,
        sku: str,
        name: str,
        unit_of_measure: str,
        quantity_requested: int,
        category: str | None = None,
        description: str | None = None,
        item_id: UUID | None = None,
        specifications: dict | None = None,
    ) -> RequestItem:
        """Add an item to a request."""
        stmt = select(Request).where(
            Request.id == request_id,
            Request.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        request = result.scalar_one_or_none()

        if not request:
            raise RequestNotFoundError(request_id)

        if request.status not in (RequestStatus.DRAFT, RequestStatus.SUBMITTED):
            raise RequestError(
                f"Cannot add items to request in {request.status.value} state",
                "INVALID_STATE",
                {"current_status": request.status.value},
            )

        if quantity_requested <= 0:
            raise RequestError("Quantity requested must be positive", "INVALID_QUANTITY")

        try:
            category_enum = coerce_item_category(category)
            uom_enum = coerce_unit_of_measure(unit_of_measure)
        except (KeyError, ValueError) as exc:
            raise RequestError(f"Invalid category or unit of measure: {exc}", "INVALID_ITEM_META")

        item = RequestItem(
            request_id=request_id,
            sku=sku,
            name=name,
            description=description,
            category=category_enum,
            unit_of_measure=uom_enum,
            quantity_requested=quantity_requested,
            quantity_fulfilled=0,
            quantity_allocated=0,
            specifications=specifications or {},
            item_id=item_id,
        )

        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def get_item(self, item_id: UUID) -> RequestItem | None:
        """Get a request item by ID."""
        stmt = select(RequestItem).where(RequestItem.id == item_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_item_quantity(
        self,
        item_id: UUID,
        quantity_requested: int | None = None,
    ) -> RequestItem:
        """Update request item quantity."""
        stmt = select(RequestItem).where(RequestItem.id == item_id).with_for_update()
        result = await self.session.execute(stmt)
        item = result.scalar_one_or_none()

        if not item:
            raise RequestItemNotFoundError(item_id)

        if quantity_requested is not None:
            if quantity_requested < 0:
                raise RequestError("Quantity requested cannot be negative", "INVALID_QUANTITY")
            item.quantity_requested = quantity_requested

        item.updated_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def remove_item(self, item_id: UUID) -> None:
        """Remove an item from a request (only if not yet allocated)."""
        stmt = select(RequestItem).where(RequestItem.id == item_id).with_for_update()
        result = await self.session.execute(stmt)
        item = result.scalar_one_or_none()

        if not item:
            raise RequestItemNotFoundError(item_id)

        if item.quantity_allocated > 0 or item.quantity_fulfilled > 0:
            raise RequestError(
                "Cannot remove item that has been allocated or fulfilled",
                "ITEM_ALREADY_IN_USE",
                {"allocated": item.quantity_allocated, "fulfilled": item.quantity_fulfilled},
            )

        await self.session.delete(item)
        await self.session.commit()

    # ═══════════════════════════════════════════════════════════════════════
    # Fulfillment Tracking
    # ═══════════════════════════════════════════════════════════════════════

    async def allocate_quantity(
        self,
        organization_id: UUID,
        item_id: UUID,
        quantity: int,
    ) -> RequestItem:
        """Allocate quantity to a request item (from allocation approval)."""
        if quantity <= 0:
            raise RequestError("Allocation quantity must be positive", "INVALID_QUANTITY")

        stmt = select(RequestItem).where(RequestItem.id == item_id).with_for_update()
        result = await self.session.execute(stmt)
        item = result.scalar_one_or_none()

        if not item:
            raise RequestItemNotFoundError(item_id)

        # Check organization
        if item.request.organization_id != organization_id:
            raise RequestError("Item belongs to different organization", "ORG_MISMATCH")

        remaining = item.quantity_requested - item.quantity_allocated
        if quantity > remaining:
            raise RequestError(
                f"Cannot allocate {quantity}, only {remaining} remaining to allocate",
                "ALLOCATION_EXCEEDS_OUTSTANDING",
                {"requested": quantity, "remaining": remaining},
            )

        item.quantity_allocated += quantity
        item.updated_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def fulfill_quantity(
        self,
        organization_id: UUID,
        item_id: UUID,
        quantity: int,
    ) -> RequestItem:
        """Fulfill quantity for a request item (from delivery confirmation)."""
        if quantity <= 0:
            raise RequestError("Fulfillment quantity must be positive", "INVALID_QUANTITY")

        stmt = select(RequestItem).where(RequestItem.id == item_id).with_for_update()
        result = await self.session.execute(stmt)
        item = result.scalar_one_or_none()

        if not item:
            raise RequestItemNotFoundError(item_id)

        if item.request.organization_id != organization_id:
            raise RequestError("Item belongs to different organization", "ORG_MISMATCH")

        remaining = item.quantity_requested - item.quantity_fulfilled
        if quantity > remaining:
            raise RequestError(
                f"Cannot fulfill {quantity}, only {remaining} remaining to fulfill",
                "FULFILLMENT_EXCEEDS_OUTSTANDING",
                {"requested": quantity, "remaining": remaining},
            )

        item.quantity_fulfilled += quantity
        item.is_fulfilled = item.quantity_fulfilled >= item.quantity_requested
        item.updated_at = datetime.utcnow()

        # Update request status
        await self._update_request_status(item.request)

        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def _update_request_status(self, request: Request) -> None:
        """Update request status based on item fulfillment."""
        # Check all items
        stmt = select(RequestItem).where(RequestItem.request_id == request.id)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        if all(item.is_fulfilled for item in items):
            request.status = RequestStatus.FULFILLED
        elif any(item.quantity_fulfilled > 0 for item in items):
            request.status = RequestStatus.PARTIALLY_FULFILLED
        elif all(item.quantity_allocated >= item.quantity_requested for item in items):
            request.status = RequestStatus.APPROVED

        request.updated_at = datetime.utcnow()

    # ═══════════════════════════════════════════════════════════════════════
    # Repository Interface Implementation
    # ═══════════════════════════════════════════════════════════════════════

    async def get_outstanding_for_optimization(
        self,
        org_id: UUID,
        *,
        statuses: Sequence[RequestStatus] | None = None,
        priorities: Sequence[RequestPriority] | None = None,
        needed_by_before: date | None = None,
    ) -> Sequence[RequestProtocol]:
        """Get requests eligible for optimization matching."""
        stmt = select(Request).where(Request.organization_id == org_id)

        if statuses:
            stmt = stmt.where(Request.status.in_(statuses))
        else:
            stmt = stmt.where(Request.status.in_([
                RequestStatus.SUBMITTED,
                RequestStatus.APPROVED,
                RequestStatus.PARTIALLY_FULFILLED,
            ]))

        if priorities:
            stmt = stmt.where(Request.priority.in_(priorities))

        if needed_by_before:
            stmt = stmt.where(Request.needed_by <= needed_by_before)

        stmt = stmt.order_by(Request.priority.desc(), Request.needed_by.asc().nulls_last())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_outstanding_for_optimization_in_session(
        self,
        session,
        org_id: UUID,
        *,
        statuses: Sequence[RequestStatus] | None = None,
        priorities: Sequence[RequestPriority] | None = None,
        needed_by_before: date | None = None,
    ) -> Sequence[RequestProtocol]:
        """Get requests eligible for optimization matching using a specific session."""
        return await self.get_outstanding_for_optimization(
            org_id=org_id,
            statuses=statuses,
            priorities=priorities,
            needed_by_before=needed_by_before,
        )

    async def get_items_for_requests(
        self, request_ids: Sequence[UUID]
    ) -> Sequence[RequestItemProtocol]:
        """Get request items for a set of requests."""
        stmt = select(RequestItem).where(RequestItem.request_id.in_(request_ids))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_items_for_requests_in_session(
        self, session, request_ids: Sequence[UUID]
    ) -> Sequence[RequestItemProtocol]:
        """Get request items for a set of requests using a specific session."""
        return await self.get_items_for_requests(request_ids)

    async def get_by_id(self, org_id: UUID, request_id: UUID) -> RequestProtocol | None:
        """Get request by ID."""
        return await self.get_request(org_id, request_id)