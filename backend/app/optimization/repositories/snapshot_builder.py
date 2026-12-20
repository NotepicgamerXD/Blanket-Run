"""Snapshot builder implementation for optimization.

This module provides the SnapshotBuilder interface implementation.
In production, this would integrate with Rudra's actual repositories.
For testing, we provide a synthetic adapter.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from app.optimization.interfaces import SnapshotBuilder
from app.optimization.repositories.transaction_manager import run_in_repeatable_read
from app.optimization.schemas import (
    InventoryBatchSnapshot,
    InventoryBatchStatus,
    OptimizationContext,
    OptimizationRunRequest,
    RequestItemSnapshot,
    RequestPriority,
    RequestStatus,
    ResourceRequestSnapshot,
)
from app.shared.contracts import (
    InventoryBatchRepository,
    RequestRepository,
)


def _enum_value(value: object) -> Any:
    """Extract raw string value when given a Python Enum member."""
    return value.value if hasattr(value, "value") else value


def _extract_metadata(obj: object) -> dict[str, Any]:
    """Extract JSON metadata dict without falling through to SQLAlchemy DeclarativeBase.metadata."""
    for attr in ("meta", "metadata"):
        val = getattr(obj, attr, None)
        if isinstance(val, dict):
            return val
    return {}


class SnapshotBuilderImpl(SnapshotBuilder):
    """Production snapshot builder using Rudra's repositories.

    This implementation uses Rudra's repository interfaces to fetch
    inventory and request data and convert them to optimizer snapshots.

    All snapshot data is read within a single REPEATABLE READ transaction
    to ensure a consistent database snapshot.
    """

    def __init__(
        self,
        inventory_repo: InventoryBatchRepository,
        request_repo: RequestRepository,
    ):
        self.inventory_repo = inventory_repo
        self.request_repo = request_repo

    async def build_inventory_snapshots(
        self,
        org_id: UUID,
        *,
        categories: Sequence[str] | None = None,
        location: str | None = None,
        exclude_expired: bool = True,
        min_quantity_available: int = 1,
    ) -> Sequence[InventoryBatchSnapshot]:
        """Build inventory batch snapshots for optimization."""
        batches = await self.inventory_repo.get_eligible_for_optimization(
            org_id,
            categories=categories,
            location=location,
            exclude_expired=exclude_expired,
            min_quantity_available=min_quantity_available,
        )

        return [
            InventoryBatchSnapshot(
                id=batch.id,
                organization_id=batch.organization_id,
                sku=batch.sku,
                name=batch.name,
                category=batch.category.value if hasattr(batch.category, "value") else batch.category,
                unit_of_measure=(
                    batch.unit_of_measure.value
                    if hasattr(batch.unit_of_measure, "value")
                    else batch.unit_of_measure
                ),
                quantity_total=batch.quantity_total,
                quantity_available=batch.quantity_available,
                quantity_reserved=batch.quantity_reserved,
                quantity_in_transit=batch.quantity_in_transit,
                status=InventoryBatchStatus(_enum_value(batch.status)),
                location=batch.location,
                expiration_date=batch.expiration_date,
                received_date=batch.received_date,
                metadata=_extract_metadata(batch),
            )
            for batch in batches
        ]

    async def build_request_snapshots(
        self,
        org_id: UUID,
        *,
        statuses: Sequence[str] | None = None,
        priorities: Sequence[str] | None = None,
        needed_by_before: date | None = None,
    ) -> Sequence[ResourceRequestSnapshot]:
        """Build request snapshots with their items for optimization."""
        request_statuses = None
        if statuses:
            request_statuses = [RequestStatus(s) for s in statuses]

        request_priorities = None
        if priorities:
            request_priorities = [RequestPriority(p) for p in priorities]

        requests = await self.request_repo.get_outstanding_for_optimization(
            org_id,
            statuses=request_statuses,
            priorities=request_priorities,
            needed_by_before=needed_by_before,
        )

        if not requests:
            return []

        # Get all request IDs
        request_ids = [r.id for r in requests]

        # Fetch all items for these requests
        items = await self.request_repo.get_items_for_requests(request_ids)

        # Group items by request
        items_by_request: dict[UUID, list] = {}
        for item in items:
            items_by_request.setdefault(item.request_id, []).append(item)

        # Build snapshots
        snapshots = []
        for request in requests:
            request_items = items_by_request.get(request.id, [])
            snapshot = ResourceRequestSnapshot(
                id=request.id,
                organization_id=request.organization_id,
                request_number=request.request_number,
                title=request.title,
                description=request.description,
                status=RequestStatus(_enum_value(request.status)),
                priority=RequestPriority(_enum_value(request.priority)),
                needed_by=request.needed_by,
                delivery_address=request.delivery_address,
                delivery_instructions=request.delivery_instructions,
                contact_name=request.contact_name,
                contact_phone=request.contact_phone,
                contact_email=request.contact_email,
                metadata=_extract_metadata(request),
                items=[
                    RequestItemSnapshot(
                        id=item.id,
                        request_id=item.request_id,
                        sku=item.sku,
                        name=item.name,
                        category=item.category.value if hasattr(item.category, "value") else item.category,
                        unit_of_measure=(
                            item.unit_of_measure.value
                            if hasattr(item.unit_of_measure, "value")
                            else item.unit_of_measure
                        ),
                        quantity_requested=item.quantity_requested,
                        quantity_fulfilled=item.quantity_fulfilled,
                        specifications=item.specifications or {},
                        is_fulfilled=item.is_fulfilled,
                    )
                    for item in request_items
                ],
            )
            snapshots.append(snapshot)

        return snapshots

    async def build_optimization_context(
        self,
        org_id: UUID,
        run_request: OptimizationRunRequest,
    ) -> OptimizationContext:
        """Build complete optimization context from run request.

        This method executes all snapshot queries within a single
        REPEATABLE READ transaction to ensure a consistent database snapshot.
        """
        # Use REPEATABLE READ transaction for consistent snapshot
        from app.core.database import SessionFactory

        async def build_context_in_transaction(session) -> OptimizationContext:
            # Temporarily bind repositories to this session
            # The repositories should use the provided session
            inventory = await self._build_inventory_snapshots_in_session(
                session, org_id,
                categories=run_request.category_filter,
                location=run_request.location_filter,
                exclude_expired=True,
                min_quantity_available=1,
            )

            requests = await self._build_request_snapshots_in_session(
                session, org_id,
                statuses=None,
                priorities=[p.value for p in run_request.priority_filter] if run_request.priority_filter else None,
                needed_by_before=run_request.needed_by_before,
            )

            return OptimizationContext(
                organization_id=org_id,
                inventory_batches=list(inventory),
                resource_requests=list(requests),
                time_limit_seconds=run_request.time_limit_seconds,
                max_solutions=run_request.max_solutions,
                min_fill_rate=run_request.min_fill_rate,
                respect_priority=run_request.respect_priority,
                respect_expiration=run_request.respect_expiration,
                respect_location=run_request.respect_location,
                run_id=None,
                generated_by=None,
            )

        return await run_in_repeatable_read(SessionFactory, build_context_in_transaction)

    async def _build_inventory_snapshots_in_session(
        self,
        session,
        org_id: UUID,
        *,
        categories: Sequence[str] | None = None,
        location: str | None = None,
        exclude_expired: bool = True,
        min_quantity_available: int = 1,
    ) -> Sequence[InventoryBatchSnapshot]:
        """Build inventory batch snapshots using the provided session."""
        batches = await self.inventory_repo.get_eligible_for_optimization_in_session(
            session, org_id,
            categories=categories,
            location=location,
            exclude_expired=exclude_expired,
            min_quantity_available=min_quantity_available,
        )

        return [
            InventoryBatchSnapshot(
                id=batch.id,
                organization_id=batch.organization_id,
                sku=batch.sku,
                name=batch.name,
                category=batch.category.value if hasattr(batch.category, "value") else batch.category,
                unit_of_measure=(
                    batch.unit_of_measure.value
                    if hasattr(batch.unit_of_measure, "value")
                    else batch.unit_of_measure
                ),
                quantity_total=batch.quantity_total,
                quantity_available=batch.quantity_available,
                quantity_reserved=batch.quantity_reserved,
                quantity_in_transit=batch.quantity_in_transit,
                status=InventoryBatchStatus(_enum_value(batch.status)),
                location=batch.location,
                expiration_date=batch.expiration_date,
                received_date=batch.received_date,
                metadata=_extract_metadata(batch),
            )
            for batch in batches
        ]

    async def _build_request_snapshots_in_session(
        self,
        session,
        org_id: UUID,
        *,
        statuses: Sequence[str] | None = None,
        priorities: Sequence[str] | None = None,
        needed_by_before: date | None = None,
    ) -> Sequence[ResourceRequestSnapshot]:
        """Build request snapshots with their items using the provided session."""
        request_statuses = None
        if statuses:
            request_statuses = [RequestStatus(s) for s in statuses]

        request_priorities = None
        if priorities:
            request_priorities = [RequestPriority(p) for p in priorities]

        requests = await self.request_repo.get_outstanding_for_optimization_in_session(
            session, org_id,
            statuses=request_statuses,
            priorities=request_priorities,
            needed_by_before=needed_by_before,
        )

        if not requests:
            return []

        # Get all request IDs
        request_ids = [r.id for r in requests]

        # Fetch all items for these requests
        items = await self.request_repo.get_items_for_requests_in_session(session, request_ids)

        # Group items by request
        items_by_request: dict[UUID, list] = {}
        for item in items:
            items_by_request.setdefault(item.request_id, []).append(item)

        # Build snapshots
        snapshots = []
        for request in requests:
            request_items = items_by_request.get(request.id, [])
            snapshot = ResourceRequestSnapshot(
                id=request.id,
                organization_id=request.organization_id,
                request_number=request.request_number,
                title=request.title,
                description=request.description,
                status=RequestStatus(_enum_value(request.status)),
                priority=RequestPriority(_enum_value(request.priority)),
                needed_by=request.needed_by,
                delivery_address=request.delivery_address,
                delivery_instructions=request.delivery_instructions,
                contact_name=request.contact_name,
                contact_phone=request.contact_phone,
                contact_email=request.contact_email,
                metadata=_extract_metadata(request),
                items=[
                    RequestItemSnapshot(
                        id=item.id,
                        request_id=item.request_id,
                        sku=item.sku,
                        name=item.name,
                        category=item.category.value if hasattr(item.category, "value") else item.category,
                        unit_of_measure=(
                            item.unit_of_measure.value
                            if hasattr(item.unit_of_measure, "value")
                            else item.unit_of_measure
                        ),
                        quantity_requested=item.quantity_requested,
                        quantity_fulfilled=item.quantity_fulfilled,
                        specifications=item.specifications or {},
                        is_fulfilled=item.is_fulfilled,
                    )
                    for item in request_items
                ],
            )
            snapshots.append(snapshot)

        return snapshots


class SyntheticSnapshotBuilder(SnapshotBuilder):
    """Test snapshot builder using synthetic data.

    This adapter is used for testing when Rudra's repositories
    are not available. It generates synthetic inventory and request data.
    """

    def __init__(
        self,
        inventory_count: int = 10,
        request_count: int = 5,
        items_per_request: int = 2,
    ):
        self.inventory_count = inventory_count
        self.request_count = request_count
        self.items_per_request = items_per_request

    async def build_inventory_snapshots(
        self,
        org_id: UUID,
        *,
        categories: Sequence[str] | None = None,
        location: str | None = None,
        exclude_expired: bool = True,
        min_quantity_available: int = 1,
    ) -> Sequence[InventoryBatchSnapshot]:
        """Generate synthetic inventory batches."""
        import random
        from uuid import uuid4

        categories = categories or ["blankets", "food", "medical", "clothing", "hygiene"]
        locations = ["Warehouse A", "Warehouse B", "Warehouse C", "Distribution Center 1", "Distribution Center 2"]

        snapshots = []
        for i in range(self.inventory_count):
            category = random.choice(categories)
            qty_total = random.randint(50, 500)
            qty_available = random.randint(0, qty_total)
            qty_reserved = random.randint(0, qty_total - qty_available)
            qty_in_transit = qty_total - qty_available - qty_reserved

            snapshot = InventoryBatchSnapshot(
                id=uuid4(),
                organization_id=org_id,
                sku=f"{category.upper()}-{i:03d}",
                name=f"{category.capitalize()} Item {i}",
                category=category,
                unit_of_measure="each",
                quantity_total=qty_total,
                quantity_available=max(qty_available, min_quantity_available),
                quantity_reserved=qty_reserved,
                quantity_in_transit=max(qty_in_transit, 0),
                status=InventoryBatchStatus.AVAILABLE,
                location=random.choice(locations) if location is None else location,
                expiration_date=None,
                received_date=date.today(),
                metadata={"synthetic": True, "batch_index": i},
            )
            snapshots.append(snapshot)

        return snapshots

    async def build_request_snapshots(
        self,
        org_id: UUID,
        *,
        statuses: Sequence[str] | None = None,
        priorities: Sequence[str] | None = None,
        needed_by_before: date | None = None,
    ) -> Sequence[ResourceRequestSnapshot]:
        """Generate synthetic resource requests."""
        import random
        from uuid import uuid4

        statuses = statuses or ["submitted", "matching", "proposal_ready"]
        priorities = priorities or ["low", "normal", "high", "urgent", "emergency"]

        snapshots = []
        for i in range(self.request_count):
            request_id = uuid4()
            items = []

            for j in range(self.items_per_request):
                item = RequestItemSnapshot(
                    id=uuid4(),
                    request_id=request_id,
                    sku=f"ITEM-{(i * self.items_per_request + j):03d}",
                    name=f"Item {i}-{j}",
                    category=random.choice(["blankets", "food", "medical", "clothing"]),
                    unit_of_measure="each",
                    quantity_requested=random.randint(10, 100),
                    quantity_fulfilled=0,
                    specifications={"size": random.choice(["small", "medium", "large"])},
                    is_fulfilled=False,
                )
                items.append(item)

            snapshot = ResourceRequestSnapshot(
                id=request_id,
                organization_id=org_id,
                request_number=f"REQ-{datetime.utcnow().strftime('%Y%m%d')}-{i:04d}",
                title=f"Synthetic Request {i}",
                description=f"Synthetic request {i} for testing",
                status=RequestStatus(random.choice(statuses)),
                priority=RequestPriority(random.choice(priorities)),
                needed_by=date.today() + timedelta(days=random.randint(1, 30)),
                delivery_address=f"Address {i}",
                delivery_instructions=f"Instructions {i}",
                contact_name=f"Contact {i}",
                contact_phone=f"555-{i:04d}",
                contact_email=f"contact{i}@example.org",
                metadata={"synthetic": True, "request_index": i},
                items=items,
            )
            snapshots.append(snapshot)

        return snapshots

    async def build_optimization_context(
        self,
        org_id: UUID,
        run_request: OptimizationRunRequest,
    ) -> OptimizationContext:
        """Build complete optimization context from run request."""
        inventory = await self.build_inventory_snapshots(
            org_id,
            categories=run_request.category_filter,
            location=run_request.location_filter,
            exclude_expired=True,
            min_quantity_available=1,
        )

        requests = await self.build_request_snapshots(
            org_id,
            statuses=None,
            priorities=[p.value for p in run_request.priority_filter] if run_request.priority_filter else None,
            needed_by_before=run_request.needed_by_before,
        )

        return OptimizationContext(
            organization_id=org_id,
            inventory_batches=list(inventory),
            resource_requests=list(requests),
            time_limit_seconds=run_request.time_limit_seconds,
            max_solutions=run_request.max_solutions,
            min_fill_rate=run_request.min_fill_rate,
            respect_priority=run_request.respect_priority,
            respect_expiration=run_request.respect_expiration,
            respect_location=run_request.respect_location,
            run_id=None,
            generated_by=None,
        )
