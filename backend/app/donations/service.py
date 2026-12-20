"""Donation service - Donation management and inventory creation."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.models import coerce_item_category, coerce_unit_of_measure
from app.donations.models import (
    Donation,
    DonationStatus,
    DonationPriority,
    DonationItem,
)
from app.inventory.service import InventoryService


class DonationError(Exception):
    """Base donation error."""

    def __init__(self, message: str, code: str = "DONATION_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message)


class DonationNotFoundError(DonationError):
    """Donation not found."""

    def __init__(self, donation_id: UUID):
        super().__init__(
            f"Donation {donation_id} not found",
            "DONATION_NOT_FOUND",
            {"donation_id": str(donation_id)},
        )


class InvalidDonationStateError(DonationError):
    """Invalid donation state for operation."""

    def __init__(self, donation_id: UUID, current_status: str, required_status: str):
        super().__init__(
            f"Donation {donation_id} is in {current_status} state, required: {required_status}",
            "INVALID_DONATION_STATE",
            {"donation_id": str(donation_id), "current_status": current_status, "required_status": required_status},
        )


class DonationService:
    """Service for managing donations and creating inventory from verified donations."""

    def __init__(
        self,
        session: AsyncSession,
        inventory_service: InventoryService | None = None,
    ):
        self.session = session
        self._inventory_service = inventory_service

    # ═══════════════════════════════════════════════════════════════════════
    # Donation Management
    # ═══════════════════════════════════════════════════════════════════════

    async def create_donation(
        self,
        organization_id: UUID,
        actor_id: UUID,
        donation_number: str,
        title: str,
        description: str | None = None,
        priority: DonationPriority = DonationPriority.NORMAL,
        donor_name: str | None = None,
        donor_email: str | None = None,
        donor_phone: str | None = None,
        donor_organization: str | None = None,
        scheduled_pickup_at: datetime | None = None,
        pickup_address: str | None = None,
        pickup_contact_name: str | None = None,
        pickup_contact_phone: str | None = None,
        meta: dict | None = None,
    ) -> Donation:
        """Create a new donation."""
        # Check if donation number already exists
        stmt = select(Donation).where(Donation.donation_number == donation_number)
        result = await self.session.execute(stmt)
        if result.scalar_one_or_none():
            raise DonationError(
                f"Donation number {donation_number} already exists",
                "DUPLICATE_DONATION_NUMBER",
                {"donation_number": donation_number},
            )

        donation = Donation(
            organization_id=organization_id,
            donation_number=donation_number,
            title=title,
            description=description,
            priority=priority,
            donor_name=donor_name,
            donor_email=donor_email,
            donor_phone=donor_phone,
            donor_organization=donor_organization,
            scheduled_pickup_at=scheduled_pickup_at,
            pickup_address=pickup_address,
            pickup_contact_name=pickup_contact_name,
            pickup_contact_phone=pickup_contact_phone,
            created_by=actor_id,
            meta={} if meta is None else meta,
        )

        self.session.add(donation)
        await self.session.commit()
        await self.session.refresh(donation)
        return donation

    async def get_donation(self, organization_id: UUID, donation_id: UUID) -> Donation | None:
        """Get a donation by ID within an organization."""
        stmt = (
            select(Donation)
            .options(selectinload(Donation.items))
            .where(
                Donation.id == donation_id,
                Donation.organization_id == organization_id,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_donation_status(
        self,
        organization_id: UUID,
        donation_id: UUID,
        status: DonationStatus,
        actor_id: UUID,
    ) -> Donation:
        """Update donation status."""
        stmt = select(Donation).where(
            Donation.id == donation_id,
            Donation.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        donation = result.scalar_one_or_none()

        if not donation:
            raise DonationNotFoundError(donation_id)

        donation.status = status
        donation.updated_at = datetime.utcnow()

        # Track timestamps for key transitions
        if status == DonationStatus.IN_TRANSIT:
            donation.actual_pickup_at = datetime.utcnow()
        elif status == DonationStatus.RECEIVED:
            donation.received_at = datetime.utcnow()
            donation.received_by = actor_id
        elif status == DonationStatus.VERIFIED:
            donation.verified_at = datetime.utcnow()
            donation.verified_by = actor_id

        await self.session.commit()
        await self.session.refresh(donation)
        return donation

    async def cancel_donation(
        self,
        organization_id: UUID,
        donation_id: UUID,
        actor_id: UUID,
        reason: str,
    ) -> Donation:
        """Cancel a donation."""
        if not reason or not reason.strip():
            raise DonationError("Cancellation reason is required", "CANCELLATION_REASON_REQUIRED")

        stmt = select(Donation).where(
            Donation.id == donation_id,
            Donation.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        donation = result.scalar_one_or_none()

        if not donation:
            raise DonationNotFoundError(donation_id)

        if donation.status in (DonationStatus.RECEIVED, DonationStatus.VERIFIED, DonationStatus.CANCELLED):
            raise DonationError(
                f"Cannot cancel donation in {donation.status.value} state",
                "INVALID_STATE",
                {"current_status": donation.status.value},
            )

        donation.status = DonationStatus.CANCELLED
        donation.updated_at = datetime.utcnow()
        donation.meta = {**(donation.meta or {}), "cancellation_reason": reason, "cancelled_by": str(actor_id)}
        await self.session.commit()
        await self.session.refresh(donation)
        return donation

    # ════════════════════════════════════════════════════════════════════════
    # Donation Items
    # ═══════════════════════════════════════════════════════════════════════

    async def add_donation_item(
        self,
        organization_id: UUID,
        donation_id: UUID,
        sku: str,
        name: str,
        unit_of_measure: str,
        quantity_pledged: int,
        category: str | None = None,
        description: str | None = None,
        item_id: UUID | None = None,
        specifications: dict | None = None,
    ) -> DonationItem:
        """Add an item to a donation."""
        stmt = select(Donation).where(
            Donation.id == donation_id,
            Donation.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        donation = result.scalar_one_or_none()

        if not donation:
            raise DonationNotFoundError(donation_id)

        if donation.status not in (DonationStatus.PENDING, DonationStatus.SCHEDULED):
            raise DonationError(
                f"Cannot add items to donation in {donation.status.value} state",
                "INVALID_STATE",
                {"current_status": donation.status.value},
            )

        if quantity_pledged <= 0:
            raise DonationError("Quantity pledged must be positive", "INVALID_QUANTITY")

        try:
            category_enum = coerce_item_category(category)
            uom_enum = coerce_unit_of_measure(unit_of_measure)
        except (KeyError, ValueError) as exc:
            raise DonationError(f"Invalid category or unit of measure: {exc}", "INVALID_ITEM_META")

        item = DonationItem(
            donation_id=donation_id,
            sku=sku,
            name=name,
            description=description,
            category=category_enum,
            unit_of_measure=uom_enum,
            quantity_pledged=quantity_pledged,
            quantity_received=0,
            quantity_verified=0,
            specifications=specifications or {},
            item_id=item_id,
        )

        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def receive_donation_items(
        self,
        organization_id: UUID,
        donation_id: UUID,
        actor_id: UUID,
        inventory_service: InventoryService | None = None,
        items: list[dict] | None = None,  # List of {item_id, quantity_received, condition_notes, is_damaged, is_expired}
    ) -> Donation:
        """Receive and verify donated items, creating inventory batches."""
        inv_svc = inventory_service or self._inventory_service or InventoryService(self.session)
        items = items or []
        stmt = select(Donation).where(
            Donation.id == donation_id,
            Donation.organization_id == organization_id,
        ).with_for_update()
        result = await self.session.execute(stmt)
        donation = result.scalar_one_or_none()

        if not donation:
            raise DonationNotFoundError(donation_id)

        if donation.status not in (DonationStatus.IN_TRANSIT, DonationStatus.RECEIVED):
            raise DonationError(
                f"Donation must be IN_TRANSIT or RECEIVED to receive items, current: {donation.status.value}",
                "INVALID_STATE",
                {"current_status": donation.status.value},
            )

        # Update donation status
        if donation.status != DonationStatus.RECEIVED:
            donation.status = DonationStatus.RECEIVED
            donation.received_at = datetime.utcnow()
            donation.received_by = actor_id

        # Process each received item
        for item_data in items:
            raw_item_id = item_data["item_id"]
            donation_item_id = raw_item_id if isinstance(raw_item_id, UUID) else UUID(str(raw_item_id))
            quantity_received = item_data["quantity_received"]
            condition_notes = item_data.get("condition_notes")
            is_damaged = item_data.get("is_damaged", False)
            is_expired = item_data.get("is_expired", False)

            # Update donation item
            stmt = select(DonationItem).where(
                DonationItem.id == donation_item_id,
                DonationItem.donation_id == donation_id,
            ).with_for_update()
            result = await self.session.execute(stmt)
            item = result.scalar_one_or_none()

            if not item:
                raise DonationError(f"Donation item {donation_item_id} not found", "ITEM_NOT_FOUND")

            item.quantity_received += quantity_received
            item.condition_notes = condition_notes
            item.is_damaged = is_damaged
            item.is_expired = is_expired
            item.updated_at = datetime.utcnow()

            # Create inventory batch for good items
            if not is_damaged and not is_expired and quantity_received > 0:
                # Use the donation SKU and details to create a batch
                await inv_svc.create_batch(
                    organization_id=organization_id,
                    sku=item.sku,
                    name=item.name,
                    category=item.category.value,
                    unit_of_measure=item.unit_of_measure.value,
                    quantity_total=quantity_received,
                    quantity_available=quantity_received,
                    location=None,  # Could be set from donation pickup location
                    expiration_date=None,  # Could be set from item data
                    received_date=datetime.utcnow().date(),
                    item_id=item.item_id,
                    name_override=item.name,
                    category_override=item.category.value,
                    unit_of_measure_override=item.unit_of_measure.value,
                    meta={
                        "donation_id": str(donation_id),
                        "donation_item_id": str(donation_item_id),
                        "condition_notes": condition_notes,
                    },
                    actor_id=actor_id,
                )

        # Check if all items received
        stmt = select(DonationItem).where(DonationItem.donation_id == donation_id)
        result = await self.session.execute(stmt)
        items = result.scalars().all()

        all_received = all(item.quantity_received >= item.quantity_pledged for item in items)
        if all_received:
            donation.status = DonationStatus.VERIFIED
            donation.verified_at = datetime.utcnow()
            donation.verified_by = actor_id

        await self.session.commit()
        await self.session.refresh(donation)
        return donation

    # ═══════════════════════════════════════════════════════════════════════
    # Queries
    # ═══════════════════════════════════════════════════════════════════════

    async def list_donations(
        self,
        organization_id: UUID,
        *,
        status: DonationStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Donation], int]:
        """List donations with pagination."""
        from sqlalchemy import func as sql_func

        stmt = select(Donation).where(Donation.organization_id == organization_id)
        count_stmt = select(sql_func.count()).where(Donation.organization_id == organization_id)

        if status:
            stmt = stmt.where(Donation.status == status)
            count_stmt = count_stmt.where(Donation.status == status)

        stmt = stmt.order_by(Donation.created_at.desc()).limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        donations = list(result.scalars().all())

        count_result = await self.session.execute(count_stmt)
        total = count_result.scalar_one()

        return donations, total