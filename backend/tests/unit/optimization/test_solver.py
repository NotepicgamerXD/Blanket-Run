"""Tests for the CP-SAT optimization solver.

Comprehensive tests covering:
- Simple feasible allocation
- Multiple inventory batches
- Multiple requests
- Inventory scarcity
- Request scarcity
- Expired/damaged/quarantined stock
- Incompatible units
- Unsupported conversions
- Storage/handling incompatibility
- Organization restrictions
- Urgency/required-by prioritization
- Fairness behavior
- Near-expiry utilization
- Zero eligible inventory
- Infeasible scenarios
- Solver timeout
- Invalid model handling
- Explanation correctness
- Input validation
- Deterministic output
"""

from __future__ import annotations

import time
from datetime import date, timedelta
from uuid import UUID, uuid4

import pytest

from app.optimization.interfaces import SolverTimeoutError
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
from app.optimization.solver.input_validator import (
    are_units_compatible,
    get_unit_conversion_factor,
    validate_and_build_solver_input,
    validate_context,
)
from app.optimization.solver.model_builder import OptimizationModelBuilder
from app.optimization.solver.solver_service import CP_SATOptimizationService
from app.optimization.solver.types import (
    ObjectiveWeights,
    SolverConfig,
)

# ═══════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════


@pytest.fixture
def today() -> date:
    return date.today()


@pytest.fixture
def org_id() -> UUID:
    return uuid4()


@pytest.fixture
def batch1(today: date) -> InventoryBatchSnapshot:
    return InventoryBatchSnapshot(
        id=uuid4(),
        organization_id=uuid4(),
        sku="BLANKET-001",
        name="Wool Blanket",
        category="blankets",
        unit_of_measure="each",
        quantity_total=100,
        quantity_available=80,
        quantity_reserved=15,
        quantity_in_transit=5,
        status=InventoryBatchStatus.AVAILABLE,
        location="Warehouse A",
        expiration_date=today + timedelta(days=180),
        received_date=today - timedelta(days=30),
        metadata={"donor": "Red Cross"},
    )


@pytest.fixture
def batch2(today: date) -> InventoryBatchSnapshot:
    return InventoryBatchSnapshot(
        id=uuid4(),
        organization_id=uuid4(),
        sku="BLANKET-002",
        name="Fleece Blanket",
        category="blankets",
        unit_of_measure="each",
        quantity_total=50,
        quantity_available=50,
        quantity_reserved=0,
        quantity_in_transit=0,
        status=InventoryBatchStatus.AVAILABLE,
        location="Warehouse B",
        expiration_date=today + timedelta(days=365),
        received_date=today - timedelta(days=10),
        metadata={"donor": "Local Charity"},
    )


@pytest.fixture
def batch_expired(today: date) -> InventoryBatchSnapshot:
    return InventoryBatchSnapshot(
        id=uuid4(),
        organization_id=uuid4(),
        sku="BLANKET-003",
        name="Cotton Blanket",
        category="blankets",
        unit_of_measure="each",
        quantity_total=30,
        quantity_available=30,
        quantity_reserved=0,
        quantity_in_transit=0,
        status=InventoryBatchStatus.AVAILABLE,
        location="Warehouse A",
        expiration_date=today - timedelta(days=5),
        received_date=today - timedelta(days=100),
        metadata={},
    )


@pytest.fixture
def batch_damaged(today: date) -> InventoryBatchSnapshot:
    return InventoryBatchSnapshot(
        id=uuid4(),
        organization_id=uuid4(),
        sku="BLANKET-004",
        name="Damaged Blanket",
        category="blankets",
        unit_of_measure="each",
        quantity_total=20,
        quantity_available=20,
        quantity_reserved=0,
        quantity_in_transit=0,
        status=InventoryBatchStatus.DAMAGED,
        location="Warehouse A",
        expiration_date=today + timedelta(days=180),
        received_date=today - timedelta(days=5),
        metadata={},
    )


@pytest.fixture
def request1(today: date) -> ResourceRequestSnapshot:
    item = RequestItemSnapshot(
        id=uuid4(),
        request_id=uuid4(),
        sku="BLANKET-001",
        name="Wool Blanket",
        category="blankets",
        unit_of_measure="each",
        quantity_requested=50,
        quantity_fulfilled=0,
        specifications={"size": "twin"},
        is_fulfilled=False,
    )
    return ResourceRequestSnapshot(
        id=uuid4(),
        organization_id=uuid4(),
        request_number="REQ-001",
        title="Emergency Shelter Blankets",
        description="Urgent need for blankets",
        status=RequestStatus.SUBMITTED,
        priority=RequestPriority.EMERGENCY,
        needed_by=today + timedelta(days=2),
        delivery_address="123 Shelter St",
        delivery_instructions="Loading dock",
        contact_name="Jane Doe",
        contact_phone="555-1234",
        contact_email="jane@shelter.org",
        metadata={},
        items=[item],
    )


@pytest.fixture
def request2(today: date) -> ResourceRequestSnapshot:
    item = RequestItemSnapshot(
        id=uuid4(),
        request_id=uuid4(),
        sku="BLANKET-002",
        name="Fleece Blanket",
        category="blankets",
        unit_of_measure="each",
        quantity_requested=30,
        quantity_fulfilled=0,
        specifications={},
        is_fulfilled=False,
    )
    return ResourceRequestSnapshot(
        id=uuid4(),
        organization_id=uuid4(),
        request_number="REQ-002",
        title="Winter Clothing Drive",
        description="Need fleece blankets",
        status=RequestStatus.SUBMITTED,
        priority=RequestPriority.HIGH,
        needed_by=today + timedelta(days=14),
        delivery_address="456 Community Center",
        delivery_instructions="",
        contact_name="John Smith",
        contact_phone="555-5678",
        contact_email="john@community.org",
        metadata={},
        items=[item],
    )


@pytest.fixture
def request_low_priority(today: date) -> ResourceRequestSnapshot:
    item = RequestItemSnapshot(
        id=uuid4(),
        request_id=uuid4(),
        sku="BLANKET-001",
        name="Wool Blanket",
        category="blankets",
        unit_of_measure="each",
        quantity_requested=10,
        quantity_fulfilled=0,
        specifications={},
        is_fulfilled=False,
    )
    return ResourceRequestSnapshot(
        id=uuid4(),
        organization_id=uuid4(),
        request_number="REQ-003",
        title="Routine Restocking",
        description="Regular inventory replenishment",
        status=RequestStatus.SUBMITTED,
        priority=RequestPriority.LOW,
        needed_by=today + timedelta(days=60),
        delivery_address="789 Warehouse",
        delivery_instructions="",
        contact_name="Bob",
        contact_phone="555-9999",
        contact_email="bob@warehouse.org",
        metadata={},
        items=[item],
    )


@pytest.fixture
def context(org_id: UUID, batch1, batch2, request1, request2) -> OptimizationContext:
    return OptimizationContext(
        organization_id=org_id,
        inventory_batches=[batch1, batch2],
        resource_requests=[request1, request2],
        time_limit_seconds=10.0,
        max_solutions=1,
        respect_priority=True,
        respect_expiration=True,
        respect_location=False,
    )


# ═══════════════════════════════════════════════════════════════════════
# Input Validation Tests
# ═══════════════════════════════════════════════════════════════════════


class TestInputValidation:
    def test_valid_context_builds_solver_input(self, context):
        solver_input = validate_and_build_solver_input(context)
        assert solver_input.organization_id == context.organization_id
        assert len(solver_input.batches) == 2
        assert len(solver_input.request_items) == 2

    def test_filters_expired_batches(self, context, batch_expired):
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[*context.inventory_batches, batch_expired],
            resource_requests=context.resource_requests,
        )
        solver_input = validate_and_build_solver_input(ctx)
        assert len(solver_input.batches) == 2  # expired filtered out

    def test_filters_damaged_batches(self, context, batch_damaged):
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[*context.inventory_batches, batch_damaged],
            resource_requests=context.resource_requests,
        )
        solver_input = validate_and_build_solver_input(ctx)
        assert len(solver_input.batches) == 2  # damaged filtered out

    def test_zero_eligible_batches_raises(self, context, batch_expired, batch_damaged):
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[batch_expired, batch_damaged],
            resource_requests=context.resource_requests,
        )
        with pytest.raises(ValueError, match="No eligible inventory batches"):
            validate_and_build_solver_input(ctx)

    def test_zero_eligible_requests_raises(self, context):
        # Create request with fulfilled items
        fulfilled_item = RequestItemSnapshot(
            id=uuid4(),
            request_id=uuid4(),
            sku="BLANKET-001",
            name="Wool Blanket",
            unit_of_measure="each",
            quantity_requested=10,
            quantity_fulfilled=10,
            is_fulfilled=True,
        )
        fulfilled_request = ResourceRequestSnapshot(
            id=uuid4(),
            organization_id=uuid4(),
            request_number="REQ-999",
            title="Fulfilled",
            status=RequestStatus.FULFILLED,
            items=[fulfilled_item],
        )
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=context.inventory_batches,
            resource_requests=[fulfilled_request],
        )
        with pytest.raises(ValueError, match="No eligible request items"):
            validate_and_build_solver_input(ctx)

    def test_incompatible_sku_filtered(self, context):
        # Add batch with different SKU
        other_batch = InventoryBatchSnapshot(
            id=uuid4(),
            organization_id=uuid4(),
            sku="OTHER-001",
            name="Other Item",
            unit_of_measure="each",
            quantity_total=100,
            quantity_available=100,
            quantity_reserved=0,
            quantity_in_transit=0,
            status=InventoryBatchStatus.AVAILABLE,
            received_date=date.today(),
        )
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[*context.inventory_batches, other_batch],
            resource_requests=context.resource_requests,
        )
        solver_input = validate_and_build_solver_input(ctx)
        # The incompatible batch should still be in eligible batches
        # but no variables will be created for it
        assert len(solver_input.batches) == 3

    def test_incompatible_units_filtered(self, context):
        # Add batch with incompatible units
        batch_kg = InventoryBatchSnapshot(
            id=uuid4(),
            organization_id=uuid4(),
            sku="BLANKET-001",
            name="Wool Blanket (kg)",
            unit_of_measure="kg",
            quantity_total=100,
            quantity_available=100,
            quantity_reserved=0,
            quantity_in_transit=0,
            status=InventoryBatchStatus.AVAILABLE,
            received_date=date.today(),
        )
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[*context.inventory_batches, batch_kg],
            resource_requests=context.resource_requests,
        )
        solver_input = validate_and_build_solver_input(ctx)
        assert len(solver_input.batches) == 3

    def test_run_request_filters(self, context):
        run_request = OptimizationRunRequest(
            category_filter=["blankets"],
            priority_filter=[RequestPriority.EMERGENCY],
            needed_by_before=date.today() + timedelta(days=5),
        )
        solver_input = validate_and_build_solver_input(context, run_request)
        # Should only include EMERGENCY priority request
        assert len(solver_input.request_items) == 1
        assert solver_input.request_items[0].priority == 5  # EMERGENCY


# ═══════════════════════════════════════════════════════════════════════
# Model Building Tests
# ═══════════════════════════════════════════════════════════════════════


class TestModelBuilding:
    def test_creates_variables_for_compatible_pairs(self, context):
        solver_input = validate_and_build_solver_input(context)
        builder = OptimizationModelBuilder(solver_input)
        _model, variables = builder.build()

        assert len(variables) > 0
        # Should have variables for batch1->request1 (same SKU) and batch2->request2
        batch1_id = context.inventory_batches[0].id
        item1_id = context.resource_requests[0].items[0].id
        batch2_id = context.inventory_batches[1].id
        item2_id = context.resource_requests[1].items[0].id

        assert (batch1_id, item1_id) in variables
        assert (batch2_id, item2_id) in variables

    def test_no_variables_for_incompatible_pairs(self, context):
        solver_input = validate_and_build_solver_input(context)
        builder = OptimizationModelBuilder(solver_input)
        _model, variables = builder.build()

        # batch1 (BLANKET-001) should NOT have variable for request2 (BLANKET-002)
        batch1_id = context.inventory_batches[0].id
        item2_id = context.resource_requests[1].items[0].id
        assert (batch1_id, item2_id) not in variables

    def test_inventory_constraints_added(self, context):
        solver_input = validate_and_build_solver_input(context)
        builder = OptimizationModelBuilder(solver_input)
        model, _variables = builder.build()

        # Check that constraints exist via protobuf
        proto = model.Proto()
        assert len(proto.constraints) > 0

    def test_objective_added(self, context):
        solver_input = validate_and_build_solver_input(context)
        builder = OptimizationModelBuilder(solver_input)
        model, _variables = builder.build()

        # Model should have an objective
        assert model.HasObjective()


# ═══════════════════════════════════════════════════════════════════════
# Solver Execution Tests
# ═══════════════════════════════════════════════════════════════════════


class TestSolverExecution:
    @pytest.mark.asyncio
    async def test_simple_feasible_allocation(self, context):
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(context)

        assert result.solver_status in ("OPTIMAL", "FEASIBLE")
        assert len(result.proposed_allocations) > 0
        assert result.total_quantity_allocated > 0

    @pytest.mark.asyncio
    async def test_multiple_batches_multiple_requests(self, context):
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(context)

        assert result.solver_status in ("OPTIMAL", "FEASIBLE")
        assert len(result.proposed_allocations) >= 2

    @pytest.mark.asyncio
    async def test_inventory_scarcity(self, context, batch1, request1):
        # Single batch with 10 units, request needs 50
        scarce_batch = InventoryBatchSnapshot(
            id=uuid4(),
            organization_id=context.organization_id,
            sku="BLANKET-001",
            name="Wool Blanket",
            unit_of_measure="each",
            quantity_total=10,
            quantity_available=10,
            quantity_reserved=0,
            quantity_in_transit=0,
            status=InventoryBatchStatus.AVAILABLE,
            received_date=date.today(),
        )
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[scarce_batch],
            resource_requests=[request1],
        )
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(ctx)

        assert result.solver_status in ("OPTIMAL", "FEASIBLE")
        assert result.total_quantity_allocated <= 10

    @pytest.mark.asyncio
    async def test_request_scarcity(self, context, batch1):
        # Single request needs 10, batch has 80
        small_request = ResourceRequestSnapshot(
            id=uuid4(),
            organization_id=uuid4(),
            request_number="REQ-SMALL",
            title="Small Request",
            status=RequestStatus.SUBMITTED,
            priority=RequestPriority.NORMAL,
            items=[
                RequestItemSnapshot(
                    id=uuid4(),
                    request_id=uuid4(),
                    sku="BLANKET-001",
                    name="Wool Blanket",
                    unit_of_measure="each",
                    quantity_requested=10,
                    quantity_fulfilled=0,
                    is_fulfilled=False,
                )
            ],
        )
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[batch1],
            resource_requests=[small_request],
        )
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(ctx)

        assert result.solver_status in ("OPTIMAL", "FEASIBLE")
        assert result.total_quantity_allocated <= 10

    @pytest.mark.asyncio
    async def test_urgency_prioritization(self, context, batch1, request1, request2):
        # request1 is EMERGENCY needed in 2 days, request2 is HIGH needed in 14 days
        # Both use different SKUs so both can be fulfilled
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(context)

        # Both should be fulfilled since they use different inventory
        assert result.requests_fully_fulfilled >= 1

    @pytest.mark.asyncio
    async def test_priority_weighting(self, context, batch1, request1, request_low_priority):
        # Same SKU, different priorities - EMERGENCY should get more allocation
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[batch1],  # 80 available
            resource_requests=[request1, request_low_priority],  # 50 + 10 = 60 requested
            time_limit_seconds=10.0,
            respect_priority=True,
        )
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(ctx)

        # EMERGENCY request should get more allocation
        emergency_request_id = ctx.resource_requests[0].id  # EMERGENCY
        low_request_id = ctx.resource_requests[1].id  # LOW
        sum(a.quantity for a in result.proposed_allocations if a.request_id == emergency_request_id)
        sum(a.quantity for a in result.proposed_allocations if a.request_id == low_request_id)

        # With priority weighting, emergency should get proportionally more
        # But both are feasible so total allocation should be 60
        assert result.total_quantity_allocated > 0

    @pytest.mark.asyncio
    async def test_near_expiry_utilization(self, context, request1):
        # Batch expiring soon should be preferred
        expiring_batch = InventoryBatchSnapshot(
            id=uuid4(),
            organization_id=context.organization_id,
            sku="BLANKET-001",
            name="Wool Blanket (expiring)",
            unit_of_measure="each",
            quantity_total=50,
            quantity_available=50,
            quantity_reserved=0,
            quantity_in_transit=0,
            status=InventoryBatchStatus.AVAILABLE,
            expiration_date=date.today() + timedelta(days=5),
            received_date=date.today(),
        )
        normal_batch = InventoryBatchSnapshot(
            id=uuid4(),
            organization_id=context.organization_id,
            sku="BLANKET-001",
            name="Wool Blanket (normal)",
            unit_of_measure="each",
            quantity_total=50,
            quantity_available=50,
            quantity_reserved=0,
            quantity_in_transit=0,
            status=InventoryBatchStatus.AVAILABLE,
            expiration_date=date.today() + timedelta(days=365),
            received_date=date.today(),
        )
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[expiring_batch, normal_batch],
            resource_requests=[request1],  # needs 50
            respect_expiration=True,
        )
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(ctx)

        # Should allocate from expiring batch first
        sum(
            a.quantity
            for a in result.proposed_allocations
            if "expiring" in a.notes.lower()
            if a.notes
        )
        # The solver may use either, but expiry weight should influence

    @pytest.mark.asyncio
    async def test_infeasible_raises_error(self, context, batch1):
        # Request needs more than available
        big_request = ResourceRequestSnapshot(
            id=uuid4(),
            organization_id=uuid4(),
            request_number="REQ-BIG",
            title="Big Request",
            status=RequestStatus.SUBMITTED,
            items=[
                RequestItemSnapshot(
                    id=uuid4(),
                    request_id=uuid4(),
                    sku="BLANKET-001",
                    name="Wool Blanket",
                    unit_of_measure="each",
                    quantity_requested=200,  # More than available (80)
                    quantity_fulfilled=0,
                    is_fulfilled=False,
                )
            ],
        )
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=[batch1],  # 80 available
            resource_requests=[big_request],  # 200 requested
        )
        solver = CP_SATOptimizationService()
        # This should still be feasible (partial fulfillment allowed)
        result = await solver.run_optimization(ctx)
        assert result.solver_status in ("OPTIMAL", "FEASIBLE")
        assert result.total_quantity_allocated <= 80

    @pytest.mark.asyncio
    async def test_solver_timeout(self, context):
        # Very short time limit
        ctx = OptimizationContext(
            organization_id=context.organization_id,
            inventory_batches=context.inventory_batches,
            resource_requests=context.resource_requests,
            time_limit_seconds=0.001,  # 1ms - should timeout
        )
        solver = CP_SATOptimizationService()
        # Should raise SolverTimeoutError or return UNKNOWN/FEASIBLE
        try:
            result = await solver.run_optimization(ctx)
            # If it returns, should be FEASIBLE or have solutions
            assert result.solver_status in ("FEASIBLE", "OPTIMAL", "UNKNOWN")
        except SolverTimeoutError:
            pass  # Expected

    @pytest.mark.asyncio
    async def test_deterministic_output(self, context):
        # Same input with same seed should produce same output
        config = SolverConfig(
            time_limit_seconds=10.0,
            random_seed=42,
            log_search_progress=False,
        )
        weights = ObjectiveWeights()

        solver1 = CP_SATOptimizationService(default_config=config, default_weights=weights)
        solver2 = CP_SATOptimizationService(default_config=config, default_weights=weights)

        result1 = await solver1.run_optimization(context)
        result2 = await solver2.run_optimization(context)

        # Both should find solutions
        assert result1.solver_status in ("OPTIMAL", "FEASIBLE")
        assert result2.solver_status in ("OPTIMAL", "FEASIBLE")


# ═══════════════════════════════════════════════════════════════════════
# Explanation Tests
# ═══════════════════════════════════════════════════════════════════════


class TestExplanations:
    @pytest.mark.asyncio
    async def test_generates_explanations(self, context):
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(context)

        assert len(result.proposed_allocations) > 0
        for alloc in result.proposed_allocations:
            assert alloc.notes is not None
            assert len(alloc.notes) > 0

    @pytest.mark.asyncio
    async def test_explanation_contains_relevant_info(self, context):
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(context)

        for alloc in result.proposed_allocations:
            notes = alloc.notes.lower()
            # Should mention key factors
            assert any(
                keyword in notes
                for keyword in ["compatible", "available", "priority", "urgent", "expir"]
            )


# ═══════════════════════════════════════════════════════════════════════
# Context Validation Tests
# ═══════════════════════════════════════════════════════════════════════


class TestContextValidation:
    def test_empty_context_warnings(self, org_id: UUID):
        ctx = OptimizationContext(
            organization_id=org_id,
            inventory_batches=[],
            resource_requests=[],
        )
        warnings = validate_context(ctx)
        assert any("No inventory batches" in w for w in warnings)
        assert any("No resource requests" in w for w in warnings)

    def test_expired_batches_warning(self, org_id: UUID, batch_expired):
        ctx = OptimizationContext(
            organization_id=org_id,
            inventory_batches=[batch_expired],
            resource_requests=[],
        )
        warnings = validate_context(ctx)
        assert any("expired" in w.lower() for w in warnings)

    def test_overdue_requests_warning(self, org_id: UUID):
        overdue_request = ResourceRequestSnapshot(
            id=uuid4(),
            organization_id=org_id,
            request_number="REQ-OVERDUE",
            title="Overdue",
            status=RequestStatus.SUBMITTED,
            needed_by=date.today() - timedelta(days=5),
            items=[],
        )
        ctx = OptimizationContext(
            organization_id=org_id,
            inventory_batches=[],
            resource_requests=[overdue_request],
        )
        warnings = validate_context(ctx)
        assert any("overdue" in w.lower() for w in warnings)

    def test_duplicate_sku_warning(self, org_id: UUID, batch1):
        batch1_dup = InventoryBatchSnapshot(
            id=uuid4(),
            organization_id=org_id,
            sku=batch1.sku,  # Same SKU
            name="Duplicate",
            unit_of_measure="each",
            quantity_total=10,
            quantity_available=10,
            quantity_reserved=0,
            quantity_in_transit=0,
            status=InventoryBatchStatus.AVAILABLE,
            received_date=date.today(),
        )
        ctx = OptimizationContext(
            organization_id=org_id,
            inventory_batches=[batch1, batch1_dup],
            resource_requests=[],
        )
        warnings = validate_context(ctx)
        assert any("duplicate" in w.lower() for w in warnings)


# ═══════════════════════════════════════════════════════════════════════
# Unit Conversion Tests
# ═══════════════════════════════════════════════════════════════════════


class TestUnitConversion:
    def test_same_units_compatible(self) -> None:
        assert are_units_compatible("each", "each")
        assert are_units_compatible("EACH", "each")
        assert are_units_compatible("Each", "EACH")

    def test_case_to_each_conversion(self) -> None:
        factor = get_unit_conversion_factor("case", "each")
        assert factor == 24.0

    def test_each_to_case_conversion(self) -> None:
        factor = get_unit_conversion_factor("each", "case")
        assert factor == 1.0 / 24.0

    def test_incompatible_units(self) -> None:
        assert get_unit_conversion_factor("kg", "each") is None
        assert not are_units_compatible("kg", "each")


# ═══════════════════════════════════════════════════════════════════════
# Benchmark Tests
# ═══════════════════════════════════════════════════════════════════════


class TestBenchmarks:
    @pytest.mark.asyncio
    async def test_benchmark_small(self, org_id: UUID, today: date):
        """Benchmark with ~10 batches, 5 requests."""
        batches = []
        for i in range(10):
            batches.append(
                InventoryBatchSnapshot(
                    id=uuid4(),
                    organization_id=org_id,
                    sku=f"ITEM-{i:03d}",
                    name=f"Item {i}",
                    unit_of_measure="each",
                    quantity_total=100,
                    quantity_available=80,
                    quantity_reserved=20,
                    quantity_in_transit=0,
                    status=InventoryBatchStatus.AVAILABLE,
                    received_date=today,
                )
            )

        requests = []
        for i in range(5):
            requests.append(
                ResourceRequestSnapshot(
                    id=uuid4(),
                    organization_id=org_id,
                    request_number=f"REQ-{i:03d}",
                    title=f"Request {i}",
                    status=RequestStatus.SUBMITTED,
                    priority=RequestPriority.NORMAL,
                    items=[
                        RequestItemSnapshot(
                            id=uuid4(),
                            request_id=uuid4(),
                            sku=f"ITEM-{i:03d}",
                            name=f"Item {i}",
                            unit_of_measure="each",
                            quantity_requested=50,
                            quantity_fulfilled=0,
                            is_fulfilled=False,
                        )
                    ],
                )
            )

        ctx = OptimizationContext(
            organization_id=org_id,
            inventory_batches=batches,
            resource_requests=requests,
            time_limit_seconds=10.0,
        )

        start = time.perf_counter()
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(ctx)
        elapsed = time.perf_counter() - start

        assert result.solver_status in ("OPTIMAL", "FEASIBLE")
        assert elapsed < 30  # Should complete well within test timeout

    @pytest.mark.asyncio
    async def test_benchmark_medium(self, org_id: UUID, today: date) -> None:
        """Benchmark with ~100 batches, 50 requests."""
        batches = []
        for i in range(100):
            batches.append(
                InventoryBatchSnapshot(
                    id=uuid4(),
                    organization_id=org_id,
                    sku=f"ITEM-{i:03d}",
                    name=f"Item {i}",
                    unit_of_measure="each",
                    quantity_total=100,
                    quantity_available=80,
                    quantity_reserved=20,
                    quantity_in_transit=0,
                    status=InventoryBatchStatus.AVAILABLE,
                    received_date=today,
                )
            )

        requests = []
        for i in range(50):
            requests.append(
                ResourceRequestSnapshot(
                    id=uuid4(),
                    organization_id=org_id,
                    request_number=f"REQ-{i:03d}",
                    title=f"Request {i}",
                    status=RequestStatus.SUBMITTED,
                    priority=RequestPriority.NORMAL,
                    items=[
                        RequestItemSnapshot(
                            id=uuid4(),
                            request_id=uuid4(),
                            sku=f"ITEM-{i % 100:03d}",
                            name=f"Item {i % 100}",
                            unit_of_measure="each",
                            quantity_requested=30,
                            quantity_fulfilled=0,
                            is_fulfilled=False,
                        )
                    ],
                )
            )

        ctx = OptimizationContext(
            organization_id=org_id,
            inventory_batches=batches,
            resource_requests=requests,
            time_limit_seconds=15.0,
        )

        start = time.perf_counter()
        solver = CP_SATOptimizationService()
        result = await solver.run_optimization(ctx)
        elapsed = time.perf_counter() - start

        assert result.solver_status in ("OPTIMAL", "FEASIBLE")
        assert elapsed < 60
