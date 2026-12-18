import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.models import Organization, User
from app.common.enums import DonationStatus
from app.common.models import Item, Unit
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.donations.models import Donation, DonationItem

logger = get_logger(__name__)


class DonationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_donation(
        self,
        organization_id: uuid.UUID,
        donor_id: uuid.UUID | None,
        items: list[dict[str, Any]],
        notes: str | None = None,
    ) -> Donation:
        # Verify organization exists
        org = await self.db.get(Organization, organization_id)
        if not org:
            raise NotFoundError('Organization', organization_id)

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

        donation = Donation(
            organization_id=organization_id,
            donor_id=donor_id,
            status=DonationStatus.DRAFT,
            notes=notes,
        )
        self.db.add(donation)
        await self.db.flush()

        for item_data in items:
            donation_item = DonationItem(
                donation_id=donation.id,
                item_id=item_data['item_id'],
                unit_id=item_data['unit_id'],
                declared_quantity=item_data['declared_quantity'],
                condition=item_data.get('condition'),
                expiry_date=item_data.get('expiry_date'),
                notes=item_data.get('notes'),
            )
            self.db.add(donation_item)

        await self.db.flush()
        await self.db.refresh(donation)
        logger.info('donation_created', donation_id=str(donation.id), org_id=str(organization_id))
        return donation

    async def get_donation(self, donation_id: uuid.UUID, organization_id: uuid.UUID) -> Donation:
        result = await self.db.execute(
            select(Donation)
            .options(selectinload(Donation.items).selectinload(DonationItem.item), selectinload(Donation.items).selectinload(DonationItem.unit))
            .where(Donation.id == donation_id, Donation.organization_id == organization_id)
        )
        donation = result.scalar_one_or_none()
        if not donation:
            raise NotFoundError('Donation', donation_id)
        return donation

    async def list_donations(
        self,
        organization_id: uuid.UUID,
        status: DonationStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Donation], int]:
        query = select(Donation).where(Donation.organization_id == organization_id)
        if status:
            query = query.where(Donation.status == status)

        # Count total
        count_query = select(Donation.id).where(Donation.organization_id == organization_id)
        if status:
            count_query = count_query.where(Donation.status == status)
        total_result = await self.db.execute(count_query)
        total = len(total_result.scalars().all())

        query = query.order_by(Donation.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(query)
        donations = result.scalars().all()

        return list(donations), total

    async def submit_donation(self, donation_id: uuid.UUID, organization_id: uuid.UUID, user_id: uuid.UUID) -> Donation:
        donation = await self.get_donation(donation_id, organization_id)

        if donation.status != DonationStatus.DRAFT:
            raise ValidationError(f'Can only submit donations in DRAFT status, current: {donation.status}')

        if not donation.items:
            raise ValidationError('Cannot submit donation without items')

        donation.status = DonationStatus.SUBMITTED
        donation.submitted_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(donation)

        logger.info('donation_submitted', donation_id=str(donation_id), user_id=str(user_id))
        return donation

    async def receive_donation(
        self,
        donation_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
        items_received: list[dict[str, Any]],
    ) -> Donation:
        donation = await self.get_donation(donation_id, organization_id)

        if donation.status not in (DonationStatus.SUBMITTED, DonationStatus.COLLECTION_PENDING):
            raise ValidationError(f'Can only receive donations in SUBMITTED or COLLECTION_PENDING status, current: {donation.status}')

        # Update each item with received quantity
        for item_data in items_received:
            donation_item = await self.db.get(DonationItem, item_data['donation_item_id'])
            if not donation_item or donation_item.donation_id != donation_id:
                raise NotFoundError('DonationItem', item_data['donation_item_id'])

            received_qty = item_data['received_quantity']
            if received_qty > donation_item.declared_quantity:
                raise ValidationError(f'Received quantity {received_qty} exceeds declared {donation_item.declared_quantity}')

            donation_item.received_quantity = received_qty
            donation_item.condition = item_data.get('condition', donation_item.condition)
            donation_item.expiry_date = item_data.get('expiry_date', donation_item.expiry_date)
            donation_item.notes = item_data.get('notes', donation_item.notes)

        donation.status = DonationStatus.RECEIVED
        donation.received_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(donation)

        logger.info('donation_received', donation_id=str(donation_id), user_id=str(user_id))
        return donation

    async def verify_donation(
        self,
        donation_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
        items_verified: list[dict[str, Any]],
    ) -> Donation:
        donation = await self.get_donation(donation_id, organization_id)

        if donation.status not in (DonationStatus.RECEIVED, DonationStatus.PARTIALLY_VERIFIED):
            raise ValidationError(f'Can only verify donations in RECEIVED or PARTIALLY_VERIFIED status, current: {donation.status}')

        all_verified = True
        any_verified = False

        for item_data in items_verified:
            donation_item = await self.db.get(DonationItem, item_data['donation_item_id'])
            if not donation_item or donation_item.donation_id != donation_id:
                raise NotFoundError('DonationItem', item_data['donation_item_id'])

            accepted = item_data['accepted_quantity']
            rejected = item_data['rejected_quantity']
            total_processed = accepted + rejected

            if total_processed > donation_item.received_quantity:
                raise ValidationError(
                    f'Processed quantity {total_processed} exceeds received {donation_item.received_quantity}'
                )

            donation_item.accepted_quantity = accepted
            donation_item.rejected_quantity = rejected
            donation_item.condition = item_data.get('condition', donation_item.condition)
            donation_item.expiry_date = item_data.get('expiry_date', donation_item.expiry_date)
            donation_item.notes = item_data.get('notes', donation_item.notes)

            if accepted > 0:
                any_verified = True
            if accepted < donation_item.received_quantity:
                all_verified = False

        if all_verified:
            donation.status = DonationStatus.VERIFIED
            donation.verified_at = datetime.now(timezone.utc)
        elif any_verified:
            donation.status = DonationStatus.PARTIALLY_VERIFIED
        else:
            # Nothing accepted - could be all rejected
            donation.status = DonationStatus.REJECTED

        await self.db.flush()
        await self.db.refresh(donation)

        logger.info('donation_verified', donation_id=str(donation_id), status=donation.status.value, user_id=str(user_id))
        return donation

    async def reject_donation(
        self,
        donation_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
        reason: str,
    ) -> Donation:
        donation = await self.get_donation(donation_id, organization_id)

        if donation.status in (DonationStatus.VERIFIED, DonationStatus.REJECTED, DonationStatus.CANCELLED):
            raise ValidationError(f'Cannot reject donation in {donation.status} status')

        donation.status = DonationStatus.REJECTED
        if donation.notes:
            donation.notes += f'\n\nRejection reason: {reason}'
        else:
            donation.notes = f'Rejection reason: {reason}'

        await self.db.flush()
        await self.db.refresh(donation)

        logger.info('donation_rejected', donation_id=str(donation_id), user_id=str(user_id))
        return donation

    async def cancel_donation(
        self,
        donation_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Donation:
        donation = await self.get_donation(donation_id, organization_id)

        if donation.status in (DonationStatus.VERIFIED, DonationStatus.REJECTED, DonationStatus.CANCELLED):
            raise ValidationError(f'Cannot cancel donation in {donation.status} status')

        donation.status = DonationStatus.CANCELLED
        await self.db.flush()
        await self.db.refresh(donation)

        logger.info('donation_cancelled', donation_id=str(donation_id), user_id=str(user_id))
        return donation