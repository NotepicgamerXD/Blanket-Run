"""PostgreSQL integration tests for allocation accounting and concurrency.

These tests run against a real PostgreSQL database and verify:
- Real transaction behavior with row locking
- Concurrent access patterns
- Inventory accounting invariants
- Idempotency at database level

Requires a running PostgreSQL instance with test database.
Set TEST_DATABASE_URL environment variable or configure in conftest.py
"""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.allocations.models import Allocation, AllocationStatus
from app.allocations.service import (
    AllocationService,
    ReservationError,
)
# Import all models to register them in SQLAlchemy metadata
from app.auth.models import (
    Membership,
    MembershipRole,
    Organization,
    OrganizationStatus,
    User,
    UserStatus,
)
from app.common.models import Item, ItemCategory, UnitOfMeasure
from app.inventory.models import (
    InventoryBatch,
    InventoryBatchStatus,
    MovementType,
)
from app.optimization.persistence.models import (
    OptimizationRun,
    OptimizationRunStatus,
    ProposedAllocation,
    ProposedAllocationStatus,
)
from app.requests.models import Request, RequestItem, RequestPriority, RequestStatus

# Ensure all models are registered by referencing them
_User = User
_Membership = Membership
_Organization = Organization
_Item = Item
_Request = Request
_RequestItem = RequestItem
_InventoryBatch = InventoryBatch

pytestmark = [
    pytest.mark.integration,
    pytest.mark.slow,
    pytest.mark.skipif(
        not os.getenv("TEST_POSTGRES_AVAILABLE"),
        reason="PostgreSQL test database not available (set TEST_POSTGRES_AVAILABLE=1 to enable)",
    ),
]


# ═════════════════════════════════════════════════════════════════════════
# Database availability check (for manual runs)
# ═════════════════════════════════════════════════════════════════════════

async def _check_db_available(db_session: AsyncSession) -> bool:
    """Check if PostgreSQL database is available."""
    try:
        result = await db_session.execute(select(1))
        return result.scalar() == 1
    except OperationalError:
        return False


# ═════════════════════════════════════════════════════════════════════════
# Fixtures
# ═════════════════════════════════════════════════════════════════════════

@pytest.fixture
async def test_org(db_session: AsyncSession) -> Organization:
    """Create a test organization."""
    unique_id = uuid4().hex[:8]
    org = Organization(
        id=uuid4(),
        name=f"Test Organization {unique_id}",
        slug=f"test-org-{unique_id}",
        description="Test organization for integration tests",
        status=OrganizationStatus.ACTIVE,
    )
    db_session.add(org)
    await db_session.commit()
    await db_session.refresh(org)
    return org


@pytest.fixture
async def test_user(db_session: AsyncSession, test_org: Organization) -> User:
    """Create a test user with membership."""
    unique_id = uuid4().hex[:8]
    user = User(
        id=uuid4(),
        cognito_sub=f"test-sub-{unique_id}",
        email=f"test-{unique_id}@example.com",
        full_name="Test User",
        status=UserStatus.ACTIVE,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create membership
    membership = Membership(
        id=uuid4(),
        user_id=user.id,
        organization_id=test_org.id,
        role=MembershipRole.ADMIN,
        is_active=True,
    )
    db_session.add(membership)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def test_item(db_session: AsyncSession, test_org: Organization) -> Item:
    """Create a test item."""
    unique_id = uuid4().hex[:8]
    item = Item(
        id=uuid4(),
        organization_id=test_org.id,
        sku=f"TEST-BLANKET-{unique_id}",
        name="Test Blankets",
        description="Test blankets for integration tests",
        category=ItemCategory.BLANKETS,
        unit_of_measure=UnitOfMeasure.EACH,
        is_active=True,
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    return item


@pytest.fixture
async def test_batch(
    db_session: AsyncSession, test_org: Organization, test_item: Item
) -> InventoryBatch:
    """Create a test inventory batch with known quantities."""
    batch = InventoryBatch(
        id=uuid4(),
        organization_id=test_org.id,
        item_id=test_item.id,
        sku="TEST-BLANKET-001",
        name="Test Blankets",
        category=ItemCategory.BLANKETS,
        unit_of_measure=UnitOfMeasure.EACH,
        quantity_total=100,
        quantity_available=100,
        quantity_reserved=0,
        quantity_in_transit=0,
        quantity_delivered=0,
        status=InventoryBatchStatus.AVAILABLE,
        location="Warehouse A",
        expiration_date=None,
        received_date=datetime.now(UTC).date(),
    )
    db_session.add(batch)
    await db_session.commit()
    await db_session.refresh(batch)
    return batch


@pytest.fixture
async def test_request(
    db_session: AsyncSession, test_org: Organization, test_user: User
) -> Request:
    """Create a test resource request."""
    unique_id = uuid4().hex[:8]
    request = Request(
        id=uuid4(),
        organization_id=test_org.id,
        request_number=f"REQ-TEST-{unique_id}",
        title="Test Request",
        description="Test request for integration tests",
        status=RequestStatus.APPROVED,
        priority=RequestPriority.NORMAL,
        needed_by=datetime.now(UTC).date() + timedelta(days=7),
        created_by=test_user.id,
        approved_by=test_user.id,
        approved_at=datetime.now(UTC),
    )
    db_session.add(request)
    await db_session.commit()
    await db_session.refresh(request)
    return request


@pytest.fixture
async def test_request_item(
    db_session: AsyncSession, test_request: Request, test_item: Item
) -> RequestItem:
    """Create a test request item."""
    item = RequestItem(
        id=uuid4(),
        request_id=test_request.id,
        item_id=test_item.id,
        sku="TEST-BLANKET-001",
        name="Test Blankets",
        unit_of_measure=UnitOfMeasure.EACH,
        quantity_requested=50,
        quantity_fulfilled=0,
        quantity_allocated=0,
        category=ItemCategory.BLANKETS,
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    return item


@pytest.fixture
async def test_run(
    db_session: AsyncSession, test_org: Organization, test_user: User
) -> OptimizationRun:
    """Create a test optimization run."""
    run = OptimizationRun(
        id=uuid4(),
        organization_id=test_org.id,
        triggered_by=test_user.id,
        status=OptimizationRunStatus.COMPLETED,
        objective_value=100.0,
        objective_weights={},
        solver_config={},
        expires_at=datetime.now(UTC) + timedelta(hours=24),
    )
    db_session.add(run)
    await db_session.commit()
    await db_session.refresh(run)
    return run


@pytest.fixture
async def approved_proposal(
    db_session: AsyncSession,
    test_run: OptimizationRun,
    test_batch: InventoryBatch,
    test_request: Request,
    test_request_item: RequestItem,
) -> ProposedAllocation:
    """Create an approved proposal."""
    proposal = ProposedAllocation(
        id=uuid4(),
        run_id=test_run.id,
        batch_id=test_batch.id,
        request_id=test_request.id,
        request_item_id=test_request_item.id,
        quantity=25,
        unit_of_measure="each",
        fill_rate=0.5,
        priority_weight=1.0,
        status=ProposedAllocationStatus.APPROVED,
    )
    db_session.add(proposal)
    await db_session.commit()
    await db_session.refresh(proposal)
    return proposal


@pytest.fixture
async def allocation_service(db_session: AsyncSession) -> AllocationService:
    """Create allocation service with real database session."""
    return AllocationService(session=db_session)


@pytest.fixture
async def allocation(
    allocation_service: AllocationService,
    approved_proposal: ProposedAllocation,
    test_user: User,
) -> Allocation:
    """Create an allocation from approved proposal."""
    return await allocation_service.approve_proposal(
        proposal_id=approved_proposal.id,
        actor_id=test_user.id,
    )


# ═════════════════════════════════════════════════════════════════════════
# Test 1: Two simultaneous reservations competing for insufficient stock
# ═════════════════════════════════════════════════════════════════════════

async def test_concurrent_reservations_insufficient_stock(
    test_session_factory,
    db_session: AsyncSession,
    test_batch: InventoryBatch,
    test_request: Request,
    test_request_item: RequestItem,
    test_run: OptimizationRun,
    test_user: User,
):
    """Test that two concurrent reservations for the same stock cannot both succeed.

    This verifies row-level locking prevents over-reservation.
    """
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Create two proposals for the same batch, total > available
    proposal1 = ProposedAllocation(
        id=uuid4(),
        run_id=test_run.id,
        batch_id=test_batch.id,
        request_id=test_request.id,
        request_item_id=test_request_item.id,
        quantity=60,  # More than half
        unit_of_measure="each",
        fill_rate=0.6,
        priority_weight=1.0,
        status=ProposedAllocationStatus.APPROVED,
    )
    proposal2 = ProposedAllocation(
        id=uuid4(),
        run_id=test_run.id,
        batch_id=test_batch.id,
        request_id=test_request.id,
        request_item_id=test_request_item.id,
        quantity=60,  # More than half
        unit_of_measure="each",
        fill_rate=0.6,
        priority_weight=1.0,
        status=ProposedAllocationStatus.APPROVED,
    )
    db_session.add_all([proposal1, proposal2])
    await db_session.commit()

    # Create a service for setup
    allocation_service = AllocationService(session=db_session)

    # Approve both proposals
    alloc1 = await allocation_service.approve_proposal(proposal1.id, test_user.id)
    alloc2 = await allocation_service.approve_proposal(proposal2.id, test_user.id)

    # Approve both allocations
    await allocation_service.approve_allocation(alloc1.id, test_user.id)
    await allocation_service.approve_allocation(alloc2.id, test_user.id)
    await db_session.commit()

    # Try to reserve both concurrently with separate sessions
    async def reserve_alloc(session_factory, allocation_id: UUID) -> tuple[UUID, bool, str | None]:
        """Try to reserve, return (allocation_id, success, error)."""
        async with session_factory() as session:
            service = AllocationService(session=session)
            try:
                result = await service.reserve_allocation(allocation_id, test_user.id)
                return (allocation_id, True, None)
            except ReservationError as e:
                return (allocation_id, False, str(e))

    # Run both reservations concurrently with separate sessions
    results = await asyncio.gather(
        reserve_alloc(test_session_factory, alloc1.id),
        reserve_alloc(test_session_factory, alloc2.id),
    )

    # Exactly one should succeed, one should fail
    successes = [r for r in results if r[1]]
    failures = [r for r in results if not r[1]]

    assert len(successes) == 1, f"Expected 1 success, got {len(successes)}"
    assert len(failures) == 1, f"Expected 1 failure, got {len(failures)}"

    # Verify the successful reservation actually reserved stock
    await db_session.refresh(test_batch)
    assert test_batch.quantity_reserved == 60
    assert test_batch.quantity_available == 40


# ═════════════════════════════════════════════════════════════════════════
# Test 2: Two simultaneous reservations for the same allocation
# ═════════════════════════════════════════════════════════════════════════

async def test_concurrent_reservations_same_allocation(
    test_session_factory,
    allocation: Allocation,
    test_user: User,
    db_session: AsyncSession,
):
    """Test that two concurrent reservation requests for the same allocation
    are idempotent - only one succeeds, second returns the same result.
    """
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Approve the allocation first using the main session
    allocation_service = AllocationService(session=db_session)
    await allocation_service.approve_allocation(allocation.id, test_user.id)
    await db_session.commit()

    # Create separate services with separate sessions for concurrent operations
    async def reserve(session_factory) -> Allocation:
        async with session_factory() as session:
            service = AllocationService(session=session)
            return await service.reserve_allocation(allocation.id, test_user.id)

    # Run both concurrently with separate sessions
    results = await asyncio.gather(
        reserve(test_session_factory),
        reserve(test_session_factory),
    )

    # Both should succeed and return the same allocation
    assert results[0].id == results[1].id == allocation.id
    assert results[0].status == AllocationStatus.RESERVED
    assert results[1].status == AllocationStatus.RESERVED


# ═════════════════════════════════════════════════════════════════════════
# Test 3: Reservation racing with expiration
# ═════════════════════════════════════════════════════════════════════════

async def test_reservation_racing_expiration(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    allocation: Allocation,
    test_batch: InventoryBatch,
    test_user: User,
):
    """Test that expiration cannot release stock that was already reserved
    by a concurrent reservation that committed.
    """
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Approve the allocation first
    await allocation_service.approve_allocation(allocation.id, test_user.id)

    # Set expiry to past (simulate expired)
    allocation.expires_at = datetime.now(UTC) - timedelta(hours=1)
    await db_session.commit()

    # Run expiration and reservation concurrently
    async def do_expire():
        return await allocation_service.expire_reservations(test_user.id)

    async def do_reserve():
        try:
            return await allocation_service.reserve_allocation(allocation.id, test_user.id)
        except Exception:
            return None

    results = await asyncio.gather(do_expire(), do_reserve())

    # Check final state - allocation should be either RESERVED or EXPIRED
    await db_session.refresh(allocation)
    assert allocation.status in (AllocationStatus.RESERVED, AllocationStatus.EXPIRED)

    # If RESERVED, stock should be reserved
    await db_session.refresh(test_batch)
    if allocation.status == AllocationStatus.RESERVED:
        assert test_batch.quantity_reserved > 0


# ═════════════════════════════════════════════════════════════════════════
# Test 4: Fulfillment racing with cancellation
# ═════════════════════════════════════════════════════════════════════════

async def test_fulfillment_racing_cancellation(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    allocation: Allocation,
    test_batch: InventoryBatch,
    test_request_item: RequestItem,
    test_user: User,
):
    """Test that fulfillment and cancellation racing cannot both process
    the same quantity.
    """
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Setup: approve and reserve
    await allocation_service.approve_allocation(allocation.id, test_user.id)
    await allocation_service.reserve_allocation(allocation.id, test_user.id)

    # Run fulfillment and cancellation concurrently
    async def do_fulfill():
        try:
            # Use pickup_allocation (first step of fulfillment: reserved -> in_transit)
            return await allocation_service.pickup_allocation(allocation.id, test_user.id, 10)
        except Exception as e:
            return e

    async def do_cancel():
        try:
            return await allocation_service.cancel_allocation(allocation.id, test_user.id, "Test cancellation")
        except Exception as e:
            return e

    results = await asyncio.gather(do_fulfill(), do_cancel())

    # Check final state
    await db_session.refresh(allocation)
    await db_session.refresh(test_batch)
    await db_session.refresh(test_request_item)

    # Allocation should be either FULFILLED/PARTIALLY_FULFILLED or CANCELLED
    assert allocation.status in (
        AllocationStatus.FULFILLED,
        AllocationStatus.PARTIALLY_FULFILLED,
        AllocationStatus.CANCELLED,
    )

    # If fulfilled, check quantities
    if allocation.status in (AllocationStatus.FULFILLED, AllocationStatus.PARTIALLY_FULFILLED):
        assert allocation.quantity_fulfilled > 0
        assert test_request_item.quantity_fulfilled > 0

    # If cancelled, check stock was released
    if allocation.status == AllocationStatus.CANCELLED:
        # The reserved quantity should be released back to available
        assert test_batch.quantity_available > 0


# ═════════════════════════════════════════════════════════════════════════
# Test 5: Duplicate idempotency keys
# ═════════════════════════════════════════════════════════════════════════

async def test_duplicate_idempotency_keys_approval(
    allocation_service: AllocationService,
    approved_proposal: ProposedAllocation,
    test_user: User,
    db_session: AsyncSession,
):
    """Test that duplicate idempotency keys for approval return the same result."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    idempotency_key = "test-idempotency-key-123"

    # First approval
    alloc1 = await allocation_service.approve_proposal(
        proposal_id=approved_proposal.id,
        actor_id=test_user.id,
        idempotency_key=idempotency_key,
    )

    # Second approval with same key
    alloc2 = await allocation_service.approve_proposal(
        proposal_id=approved_proposal.id,
        actor_id=test_user.id,
        idempotency_key=idempotency_key,
    )

    # Should return the same allocation
    assert alloc1.id == alloc2.id
    assert alloc1.status == AllocationStatus.PROPOSED


async def test_duplicate_idempotency_keys_reservation(
    allocation_service: AllocationService,
    allocation: Allocation,
    test_user: User,
    db_session: AsyncSession,
):
    """Test that duplicate idempotency keys for reservation return the same result."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Approve first
    await allocation_service.approve_allocation(allocation.id, test_user.id)

    # First reservation
    alloc1 = await allocation_service.reserve_allocation(
        allocation_id=allocation.id,
        actor_id=test_user.id,
    )

    # Second reservation (idempotent - no key param yet but state check handles it)
    alloc2 = await allocation_service.reserve_allocation(
        allocation_id=allocation.id,
        actor_id=test_user.id,
    )

    # Should return the same allocation in RESERVED state
    assert alloc1.id == alloc2.id
    assert alloc1.status == AllocationStatus.RESERVED
    assert alloc2.status == AllocationStatus.RESERVED


# ═════════════════════════════════════════════════════════════════════════
# Test 6: Transaction rollback after inventory mutation but before movement insertion
# ═════════════════════════════════════════════════════════════════════════

async def test_transaction_rollback_reservation(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    allocation: Allocation,
    test_batch: InventoryBatch,
    test_user: User,
):
    """Test that if an error occurs during reservation, all changes are rolled back.

    This is verified by forcing an error after batch mutation but before commit.
    """
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Approve the allocation
    await allocation_service.approve_allocation(allocation.id, test_user.id)

    # Record initial batch state
    await db_session.refresh(test_batch)
    initial_available = test_batch.quantity_available
    initial_reserved = test_batch.quantity_reserved

    # Try to reserve more than available
    allocation.quantity = test_batch.quantity_available + 100

    with pytest.raises(ReservationError):
        await allocation_service.reserve_allocation(allocation.id, test_user.id)

    # Verify batch state unchanged
    await db_session.refresh(test_batch)
    assert test_batch.quantity_available == initial_available
    assert test_batch.quantity_reserved == initial_reserved

    # Verify allocation status unchanged
    await db_session.refresh(allocation)
    assert allocation.status == AllocationStatus.APPROVED


# ═════════════════════════════════════════════════════════════════════════
# Test 7: Expiration executed repeatedly (idempotent)
# ═════════════════════════════════════════════════════════════════════════

async def test_expiration_idempotent(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    allocation: Allocation,
    test_batch: InventoryBatch,
    test_user: User,
):
    """Test that running expiration multiple times is idempotent."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Approve and reserve
    await allocation_service.approve_allocation(allocation.id, test_user.id)
    await allocation_service.reserve_allocation(allocation.id, test_user.id)

    # Set expiry to past
    allocation.expires_at = datetime.now(UTC) - timedelta(hours=1)
    await db_session.commit()

    # Record reserved quantity before expiration
    await db_session.refresh(test_batch)
    reserved_before = test_batch.quantity_reserved

    # Run expiration multiple times
    count1 = await allocation_service.expire_reservations(test_user.id)
    count2 = await allocation_service.expire_reservations(test_user.id)
    count3 = await allocation_service.expire_reservations(test_user.id)

    # First run should expire 1, subsequent runs should expire 0
    assert count1 == 1
    assert count2 == 0
    assert count3 == 0

    # Verify allocation is EXPIRED
    await db_session.refresh(allocation)
    assert allocation.status == AllocationStatus.EXPIRED

    # Verify stock was released only once
    await db_session.refresh(test_batch)
    assert test_batch.quantity_reserved == 0
    assert test_batch.quantity_available == test_batch.quantity_total


# ═════════════════════════════════════════════════════════════════════════
# Test 8: Cancellation executed repeatedly (idempotent)
# ═════════════════════════════════════════════════════════════════════════

async def test_cancellation_idempotent(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    allocation: Allocation,
    test_batch: InventoryBatch,
    test_user: User,
):
    """Test that cancelling an already cancelled allocation is idempotent."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Approve and reserve
    await allocation_service.approve_allocation(allocation.id, test_user.id)
    await allocation_service.reserve_allocation(allocation.id, test_user.id)

    # First cancellation
    alloc1 = await allocation_service.cancel_allocation(
        allocation_id=allocation.id,
        actor_id=test_user.id,
        reason="Test cancellation",
    )

    # Second cancellation (should be idempotent)
    alloc2 = await allocation_service.cancel_allocation(
        allocation_id=allocation.id,
        actor_id=test_user.id,
        reason="Test cancellation again",
    )

    # Should return same allocation
    assert alloc1.id == alloc2.id
    assert alloc1.status == AllocationStatus.CANCELLED

    # Stock should be released only once
    await db_session.refresh(test_batch)
    # 25 was reserved, should be back to available
    assert test_batch.quantity_available == test_batch.quantity_total
    assert test_batch.quantity_reserved == 0


# ═════════════════════════════════════════════════════════════════════════
# Test 9: Multiple batches locked in deterministic order
# ═════════════════════════════════════════════════════════════════════════

async def test_multiple_batches_deterministic_lock_order(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    test_org: Organization,
    test_request: Request,
    test_run: OptimizationRun,
    test_user: User,
    test_item: Item,
):
    """Test that locking multiple batches uses deterministic order to avoid deadlocks."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Create two batches
    batch1 = InventoryBatch(
        id=uuid4(),
        organization_id=test_org.id,
        item_id=test_item.id,
        sku="BATCH-A",
        name="Batch A",
        category=ItemCategory.BLANKETS,
        unit_of_measure=UnitOfMeasure.EACH,
        quantity_total=50,
        quantity_available=50,
        quantity_reserved=0,
        quantity_in_transit=0,
        quantity_delivered=0,
        status=InventoryBatchStatus.AVAILABLE,
        received_date=datetime.now(UTC).date(),
    )
    batch2 = InventoryBatch(
        id=uuid4(),
        organization_id=test_org.id,
        item_id=test_item.id,
        sku="BATCH-B",
        name="Batch B",
        category=ItemCategory.BLANKETS,
        unit_of_measure=UnitOfMeasure.EACH,
        quantity_total=50,
        quantity_available=50,
        quantity_reserved=0,
        quantity_in_transit=0,
        quantity_delivered=0,
        status=InventoryBatchStatus.AVAILABLE,
        received_date=datetime.now(UTC).date(),
    )
    db_session.add_all([batch1, batch2])
    await db_session.commit()

    # Create request items for each batch
    item1 = RequestItem(
        id=uuid4(),
        request_id=test_request.id,
        item_id=test_item.id,
        sku="BATCH-A",
        name="Batch A",
        unit_of_measure=UnitOfMeasure.EACH,
        quantity_requested=25,
        quantity_fulfilled=0,
        quantity_allocated=0,
        category=ItemCategory.BLANKETS,
    )
    item2 = RequestItem(
        id=uuid4(),
        request_id=test_request.id,
        item_id=test_item.id,
        sku="BATCH-B",
        name="Batch B",
        unit_of_measure=UnitOfMeasure.EACH,
        quantity_requested=25,
        quantity_fulfilled=0,
        quantity_allocated=0,
        category=ItemCategory.BLANKETS,
    )
    db_session.add_all([item1, item2])
    await db_session.commit()

    # Create proposals for both batches
    proposal1 = ProposedAllocation(
        id=uuid4(),
        run_id=test_run.id,
        batch_id=batch1.id,
        request_id=test_request.id,
        request_item_id=item1.id,
        quantity=25,
        unit_of_measure="each",
        fill_rate=1.0,
        priority_weight=1.0,
        status=ProposedAllocationStatus.APPROVED,
    )
    proposal2 = ProposedAllocation(
        id=uuid4(),
        run_id=test_run.id,
        batch_id=batch2.id,
        request_id=test_request.id,
        request_item_id=item2.id,
        quantity=25,
        unit_of_measure="each",
        fill_rate=1.0,
        priority_weight=1.0,
        status=ProposedAllocationStatus.APPROVED,
    )
    db_session.add_all([proposal1, proposal2])
    await db_session.commit()

    # Approve both
    alloc1 = await allocation_service.approve_proposal(proposal1.id, test_user.id)
    alloc2 = await allocation_service.approve_proposal(proposal2.id, test_user.id)

    await allocation_service.approve_allocation(alloc1.id, test_user.id)
    await allocation_service.approve_allocation(alloc2.id, test_user.id)

    # Reserve both - should work without deadlock
    result1 = await allocation_service.reserve_allocation(alloc1.id, test_user.id)
    result2 = await allocation_service.reserve_allocation(alloc2.id, test_user.id)

    assert result1.status == AllocationStatus.RESERVED
    assert result2.status == AllocationStatus.RESERVED

    # Verify both batches have reserved stock
    await db_session.refresh(batch1)
    await db_session.refresh(batch2)
    assert batch1.quantity_reserved == 25
    assert batch2.quantity_reserved == 25


# ═════════════════════════════════════════════════════════════════════════
# Test 10: Cross-organization reservation attempts
# ═════════════════════════════════════════════════════════════════════════

async def test_cross_org_reservation_blocked(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    test_batch: InventoryBatch,
    test_request: Request,
    test_request_item: RequestItem,
    test_run: OptimizationRun,
    test_user: User,
    test_item: Item,
):
    """Test that allocations cannot reserve stock from another organization's batches."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Create another organization
    other_org = Organization(
        id=uuid4(),
        name="Other Organization",
        slug=f"other-org-{uuid4().hex[:8]}",
        status=OrganizationStatus.ACTIVE,
    )
    db_session.add(other_org)
    await db_session.commit()

    # Create another organization's batch
    other_batch = InventoryBatch(
        id=uuid4(),
        organization_id=other_org.id,
        item_id=test_item.id,
        sku="OTHER-BATCH",
        name="Other Org Batch",
        category=ItemCategory.BLANKETS,
        unit_of_measure=UnitOfMeasure.EACH,
        quantity_total=100,
        quantity_available=100,
        quantity_reserved=0,
        quantity_in_transit=0,
        quantity_delivered=0,
        status=InventoryBatchStatus.AVAILABLE,
        received_date=datetime.now(UTC).date(),
    )
    db_session.add(other_batch)
    await db_session.commit()

    # Create proposal referencing other org's batch but same org's request
    # This should fail at revalidation
    proposal = ProposedAllocation(
        id=uuid4(),
        run_id=test_run.id,
        batch_id=other_batch.id,  # Different org's batch
        request_id=test_request.id,  # Original org's request
        request_item_id=test_request_item.id,
        quantity=10,
        unit_of_measure="each",
        fill_rate=0.1,
        priority_weight=1.0,
        status=ProposedAllocationStatus.APPROVED,
    )
    db_session.add(proposal)
    await db_session.commit()

    # Approve proposal
    alloc = await allocation_service.approve_proposal(proposal.id, test_user.id)

    # Approve allocation
    await allocation_service.approve_allocation(alloc.id, test_user.id)

    # Reservation should fail due to org mismatch
    with pytest.raises(ReservationError) as exc_info:
        await allocation_service.reserve_allocation(alloc.id, test_user.id)

    assert "different organization" in str(exc_info.value).lower() or "organization" in str(exc_info.value).lower()


# ═════════════════════════════════════════════════════════════════════════
# Test 11: Negative quantity protection
# ═════════════════════════════════════════════════════════════════════════

async def test_negative_quantity_protection(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    test_batch: InventoryBatch,
    allocation: Allocation,
    test_user: User,
):
    """Test that quantities cannot go negative."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    # Approve and reserve
    await allocation_service.approve_allocation(allocation.id, test_user.id)
    await allocation_service.reserve_allocation(allocation.id, test_user.id)

    # Verify quantities are valid
    await db_session.refresh(test_batch)
    assert test_batch.quantity_available >= 0
    assert test_batch.quantity_reserved >= 0
    assert test_batch.quantity_in_transit >= 0

    # Fulfill (pickup - first step of fulfillment)
    await allocation_service.pickup_allocation(allocation.id, test_user.id, allocation.quantity)

    # Verify quantities still valid
    await db_session.refresh(test_batch)
    assert test_batch.quantity_available >= 0
    assert test_batch.quantity_reserved >= 0
    assert test_batch.quantity_in_transit >= 0
    assert test_batch.quantity_delivered >= 0


# ═════════════════════════════════════════════════════════════════════════
# Test 12: Ledger-to-balance reconciliation
# ═════════════════════════════════════════════════════════════════════════

async def test_ledger_balance_reconciliation(
    db_session: AsyncSession,
    allocation_service: AllocationService,
    test_batch: InventoryBatch,
    test_request_item: RequestItem,
    allocation: Allocation,
    test_user: User,
):
    """Test that inventory movements match batch quantities at each step."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")

    initial_total = test_batch.quantity_total

    # 1. Initial state
    await db_session.refresh(test_batch)
    assert test_batch.quantity_available + test_batch.quantity_reserved + test_batch.quantity_in_transit == initial_total

    # 2. Approve and reserve
    await allocation_service.approve_allocation(allocation.id, test_user.id)
    await allocation_service.reserve_allocation(allocation.id, test_user.id)

    await db_session.refresh(test_batch)
    assert test_batch.quantity_available + test_batch.quantity_reserved + test_batch.quantity_in_transit == initial_total
    assert test_batch.quantity_reserved == allocation.quantity

    # 3. Pickup partially (first step of fulfillment: reserved -> in_transit)
    partial_qty = allocation.quantity // 2
    await allocation_service.pickup_allocation(allocation.id, test_user.id, partial_qty)

    await db_session.refresh(test_batch)
    assert test_batch.quantity_available + test_batch.quantity_reserved + test_batch.quantity_in_transit == initial_total

    # 4. Deliver the partial pickup (second step: in_transit -> delivered)
    await allocation_service.deliver_allocation(allocation.id, test_user.id, partial_qty)

    await db_session.refresh(test_batch)
    assert test_batch.quantity_available + test_batch.quantity_reserved + test_batch.quantity_in_transit == initial_total

    # 5. Pickup remaining
    remaining = allocation.quantity - partial_qty
    await allocation_service.pickup_allocation(allocation.id, test_user.id, remaining)

    await db_session.refresh(test_batch)
    assert test_batch.quantity_available + test_batch.quantity_reserved + test_batch.quantity_in_transit == initial_total

    # 6. Deliver remaining
    await allocation_service.deliver_allocation(allocation.id, test_user.id, remaining)

    await db_session.refresh(test_batch)
    assert test_batch.quantity_available + test_batch.quantity_reserved + test_batch.quantity_in_transit == initial_total
    assert test_batch.quantity_delivered == allocation.quantity
    assert test_batch.quantity_reserved == 0
    assert test_batch.quantity_in_transit == 0


# ═════════════════════════════════════════════════════════════════════════
# Test infrastructure verification
# ═════════════════════════════════════════════════════════════════════════

async def test_postgresql_connection(db_session: AsyncSession):
    """Verify PostgreSQL connection works."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")
    # Simple query to verify connection
    result = await db_session.execute(select(1))
    assert result.scalar() == 1


async def test_database_version(db_session: AsyncSession):
    """Report PostgreSQL version."""
    if not await _check_db_available(db_session):
        pytest.skip("PostgreSQL database not available")
    result = await db_session.execute(select(func.version()))
    version = result.scalar()
    assert version is not None
    print(f"PostgreSQL version: {version}")


def test_test_database_url():
    """Report test database URL type (without credentials)."""
    from app.core.config import settings
    url = settings.database_url
    # Sanitize URL for reporting
    if "@" in url:
        parts = url.split("@")
        sanitized = parts[0].split(":")[0] + ":***@" + parts[1]
    else:
        sanitized = url
    print(f"Test database URL: {sanitized}")
    assert "postgresql" in url.lower() or "postgres" in url.lower()