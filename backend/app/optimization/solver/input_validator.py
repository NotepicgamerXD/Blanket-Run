"""Input validation for the CP-SAT optimizer.

Validates optimization context and converts API DTOs to solver internal types.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from uuid import UUID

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
from app.optimization.solver.types import (
    BatchData,
    CompatibilityMatrix,
    ObjectiveWeights,
    RequestItemData,
    SolverConfig,
    SolverInput,
)

# ═══════════════════════════════════════════════════════════════════════
# Priority Mapping
# ═══════════════════════════════════════════════════════════════════════

_PRIORITY_TO_NUMERIC: Mapping[RequestPriority, int] = {
    RequestPriority.LOW: 1,
    RequestPriority.NORMAL: 2,
    RequestPriority.HIGH: 3,
    RequestPriority.URGENT: 4,
    RequestPriority.EMERGENCY: 5,
}


# ═══════════════════════════════════════════════════════════════════════
# Unit Compatibility
# ═══════════════════════════════════════════════════════════════════════

# Defines compatible unit conversions. Key: (from_unit, to_unit) -> scale_factor
# scale_factor means: 1 from_unit = scale_factor to_unit
# e.g., ("case", "each") -> 24 means 1 case = 24 each
_UNIT_CONVERSIONS: Mapping[tuple[str, str], float] = {
    ("case", "each"): 24.0,
    ("pallet", "case"): 48.0,
    ("pallet", "each"): 1152.0,
    ("box", "each"): 12.0,
    ("pack", "each"): 6.0,
    ("dozen", "each"): 12.0,
    ("kg", "g"): 1000.0,
    ("g", "kg"): 0.001,
    ("lb", "oz"): 16.0,
    ("l", "ml"): 1000.0,
    ("ml", "l"): 0.001,
}


def get_unit_conversion_factor(from_unit: str, to_unit: str) -> float | None:
    """Get conversion factor between units.

    Returns:
        Scale factor such that 1 from_unit = factor to_unit.
        Returns None if no conversion exists (units incompatible).
        Returns 1.0 if units are identical (case-insensitive).
    """
    from_u = from_unit.lower().strip()
    to_u = to_unit.lower().strip()

    if from_u == to_u:
        return 1.0

    # Check direct conversion
    factor = _UNIT_CONVERSIONS.get((from_u, to_u))
    if factor is not None:
        return factor

    # Check reverse conversion
    reverse_factor = _UNIT_CONVERSIONS.get((to_u, from_u))
    if reverse_factor is not None:
        return 1.0 / reverse_factor

    return None


def are_units_compatible(unit1: str, unit2: str) -> bool:
    """Check if two units are compatible (same or convertible)."""
    return get_unit_conversion_factor(unit1, unit2) is not None


# ═══════════════════════════════════════════════════════════════════════
# Compatibility Checking
# ═══════════════════════════════════════════════════════════════════════


def check_batch_eligibility(batch: InventoryBatchSnapshot, today: date) -> tuple[bool, str | None]:
    """Check if batch is eligible for allocation.

    Returns:
        Tuple of (eligible, reason_if_not_eligible)
    """
    if batch.status != InventoryBatchStatus.AVAILABLE:
        return False, f"Batch status is {batch.status.value}, not AVAILABLE"

    if batch.quantity_available <= 0:
        return False, "No available quantity"

    if batch.expiration_date is not None and batch.expiration_date < today:
        return False, f"Batch expired on {batch.expiration_date}"

    return True, None


def check_request_eligibility(request: ResourceRequestSnapshot) -> tuple[bool, str | None]:
    """Check if request is eligible for matching.

    Returns:
        Tuple of (eligible, reason_if_not_eligible)
    """
    eligible_statuses = {
        RequestStatus.SUBMITTED,
        RequestStatus.MATCHING,
        RequestStatus.PROPOSAL_READY,
        RequestStatus.APPROVED,
        RequestStatus.PARTIALLY_FULFILLED,
    }

    if request.status not in eligible_statuses:
        return False, f"Request status is {request.status.value}, not eligible for matching"

    if not any(item.can_be_fulfilled() for item in request.items):
        return False, "No request items can be fulfilled"

    return True, None


def check_item_eligibility(item: RequestItemSnapshot) -> tuple[bool, str | None]:
    """Check if request item can be fulfilled.

    Returns:
        Tuple of (eligible, reason_if_not_eligible)
    """
    if item.is_fulfilled:
        return False, "Item already fulfilled"

    if item.quantity_outstanding <= 0:
        return False, "No outstanding quantity"

    return True, None


def check_compatibility(
    batch: InventoryBatchSnapshot,
    item: RequestItemSnapshot,
) -> tuple[bool, str | None]:
    """Check if batch and request item are compatible.

    Returns:
        Tuple of (compatible, reason_if_not_compatible)
    """
    # SKU match
    if batch.sku != item.sku:
        return False, f"SKU mismatch: batch={batch.sku}, item={item.sku}"

    # Category match (if both specified)
    if batch.category and item.category and batch.category != item.category:
        return False, f"Category mismatch: batch={batch.category}, item={item.category}"

    # Unit compatibility
    if not are_units_compatible(batch.unit_of_measure, item.unit_of_measure):
        return False, (
            f"Incompatible units: batch={batch.unit_of_measure}, item={item.unit_of_measure}"
        )

    # Specification matching (if item has specifications)
    if item.specifications:
        for key, value in item.specifications.items():
            batch_value = batch.metadata.get(key)
            if batch_value is not None and str(batch_value) != str(value):
                return False, f"Specification mismatch on {key}: batch={batch_value}, item={value}"

    return True, None


# ═══════════════════════════════════════════════════════════════════════
# Main Validation Function
# ═══════════════════════════════════════════════════════════════════════


def validate_and_build_solver_input(
    context: OptimizationContext,
    run_request: OptimizationRunRequest | None = None,
) -> SolverInput:
    """Validate optimization context and build solver input.

    This is the main entry point for input validation. It:
    1. Filters eligible batches and requests
    2. Checks all compatibility constraints
    3. Builds compatibility matrix
    4. Creates solver configuration and weights
    5. Returns validated SolverInput ready for model building

    Args:
        context: Optimization context with snapshots
        run_request: Optional run request with additional filters

    Returns:
        Validated SolverInput

    Raises:
        ValueError: If input validation fails (e.g., no eligible batches/requests)
    """
    today = date.today()
    run_id = context.run_id
    warnings: list[str] = []

    # Apply run request filters if provided
    batches = list(context.inventory_batches)
    requests = list(context.resource_requests)

    if run_request:
        if run_request.category_filter:
            batches = [b for b in batches if b.category in run_request.category_filter]
            requests = [
                r
                for r in requests
                if any(item.category in run_request.category_filter for item in r.items)
            ]

        if run_request.location_filter:
            batches = [b for b in batches if b.location == run_request.location_filter]

        if run_request.priority_filter:
            requests = [r for r in requests if r.priority in run_request.priority_filter]

        if run_request.needed_by_before:
            requests = [
                r
                for r in requests
                if r.needed_by is None or r.needed_by <= run_request.needed_by_before
            ]

    # Filter eligible batches
    eligible_batches: list[BatchData] = []
    for batch in batches:
        eligible, reason = check_batch_eligibility(batch, today)
        if eligible:
            eligible_batches.append(
                BatchData(
                    id=batch.id,
                    sku=batch.sku,
                    name=batch.name,
                    category=batch.category,
                    unit_of_measure=batch.unit_of_measure,
                    quantity_available=batch.quantity_available,
                    expiration_date=batch.expiration_date,
                    location=batch.location,
                    received_date=batch.received_date,
                    metadata=batch.metadata,
                    eligible=True,
                )
            )
        else:
            warnings.append(f"Batch {batch.id} ({batch.sku}) not eligible: {reason}")

    # Filter eligible requests and items
    eligible_request_items: list[RequestItemData] = []
    eligible_request_ids: set[UUID] = set()

    for request in requests:
        req_eligible, req_reason = check_request_eligibility(request)
        if not req_eligible:
            warnings.append(
                f"Request {request.id} ({request.request_number}) not eligible: {req_reason}"
            )
            continue

        eligible_request_ids.add(request.id)

        for item in request.items:
            item_eligible, item_reason = check_item_eligibility(item)
            if not item_eligible:
                warnings.append(
                    f"Item {item.id} in request {request.id} not eligible: {item_reason}"
                )
                continue

            priority_numeric = _PRIORITY_TO_NUMERIC.get(request.priority, 2)

            eligible_request_items.append(
                RequestItemData(
                    id=item.id,
                    request_id=request.id,
                    request_number=request.request_number,
                    sku=item.sku,
                    name=item.name,
                    category=item.category,
                    unit_of_measure=item.unit_of_measure,
                    quantity_outstanding=item.quantity_outstanding,
                    priority=priority_numeric,
                    needed_by=request.needed_by,
                    delivery_location=request.delivery_address,
                    specifications=item.specifications,
                    eligible=True,
                )
            )

    # Validation checks
    if not eligible_batches:
        raise ValueError("No eligible inventory batches available for allocation")

    if not eligible_request_items:
        raise ValueError("No eligible request items to fulfill")

    # Apply size limits from config
    config = SolverConfig(
        time_limit_seconds=context.time_limit_seconds,
        max_solutions=context.max_solutions,
    )

    if config.max_num_batches > 0 and len(eligible_batches) > config.max_num_batches:
        # Keep batches with most available quantity
        eligible_batches.sort(key=lambda b: b.quantity_available, reverse=True)
        eligible_batches = eligible_batches[: config.max_num_batches]
        warnings.append(f"Limited to {config.max_num_batches} batches (max_num_batches)")

    if config.max_num_requests > 0 and len(eligible_request_items) > config.max_num_requests:
        # Keep requests with highest priority
        eligible_request_items.sort(
            key=lambda i: (i.priority, -i.quantity_outstanding), reverse=True
        )
        eligible_request_items = eligible_request_items[: config.max_num_requests]
        warnings.append(f"Limited to {config.max_num_requests} request items (max_num_requests)")

    # Build compatibility matrix
    compatibility = build_compatibility_matrix(eligible_batches, eligible_request_items)

    # Build objective weights from context
    weights = ObjectiveWeights(
        priority_weight=10.0 if context.respect_priority else 0.0,
        urgency_weight=5.0 if context.respect_priority else 0.0,
        fairness_weight=2.0,
        expiry_weight=3.0 if context.respect_expiration else 0.0,
        proximity_weight=1.0 if context.respect_location else 0.0,
        fill_rate_weight=8.0,
    )

    return SolverInput(
        organization_id=context.organization_id,
        batches=eligible_batches,
        request_items=eligible_request_items,
        config=config,
        weights=weights,
        compatibility=compatibility,
        run_id=run_id,
    )


def build_compatibility_matrix(
    batches: Sequence[BatchData],
    request_items: Sequence[RequestItemData],
) -> CompatibilityMatrix:
    """Build pre-computed compatibility matrix.

    This is used during model construction to avoid repeated checks.
    """
    # batch_id -> request_item_id -> (compatible: bool, reason: str | None, conversion_factor: float)
    compat: dict[UUID, dict[UUID, tuple[bool, str | None, float]]] = {}

    # Create snapshot-like objects for compatibility checking
    batch_snapshots = {
        b.id: InventoryBatchSnapshot(
            id=b.id,
            organization_id=UUID(int=0),  # Not used in compatibility check
            sku=b.sku,
            name=b.name,
            category=b.category,
            unit_of_measure=b.unit_of_measure,
            quantity_total=b.quantity_available,  # Approximate
            quantity_available=b.quantity_available,
            quantity_reserved=0,
            quantity_in_transit=0,
            status=InventoryBatchStatus.AVAILABLE,
            location=b.location,
            expiration_date=b.expiration_date,
            received_date=b.received_date,
            metadata=dict(b.metadata),
        )
        for b in batches
    }

    item_snapshots = {
        i.id: RequestItemSnapshot(
            id=i.id,
            request_id=i.request_id,
            sku=i.sku,
            name=i.name,
            category=i.category,
            unit_of_measure=i.unit_of_measure,
            quantity_requested=i.quantity_outstanding,
            quantity_fulfilled=0,
            specifications=dict(i.specifications),
            is_fulfilled=False,
        )
        for i in request_items
    }

    for batch in batches:
        compat[batch.id] = {}
        batch_snap = batch_snapshots[batch.id]
        for item in request_items:
            item_snap = item_snapshots[item.id]
            compatible, reason = check_compatibility(batch_snap, item_snap)
            if compatible:
                # Compute unit conversion factor: 1 batch_unit = factor request_item_units
                conversion_factor = get_unit_conversion_factor(
                    batch.unit_of_measure, item.unit_of_measure
                )
                if conversion_factor is None:
                    conversion_factor = 1.0
            else:
                conversion_factor = 1.0
            compat[batch.id][item.id] = (compatible, reason, conversion_factor)

    return CompatibilityMatrix(compatibility=compat)


# ═══════════════════════════════════════════════════════════════════════
# Context Validation (for interface)
# ═══════════════════════════════════════════════════════════════════════


def validate_context(context: OptimizationContext) -> list[str]:
    """Validate optimization context for common issues.

    Returns list of warning messages (empty if valid).
    """
    warnings = []

    if not context.inventory_batches:
        warnings.append("No inventory batches in context")

    if not context.resource_requests:
        warnings.append("No resource requests in context")

    # Check for expired batches
    today = date.today()
    expired_batches = [
        b for b in context.inventory_batches if b.expiration_date and b.expiration_date < today
    ]
    if expired_batches:
        warnings.append(f"{len(expired_batches)} expired batches in context")

    # Check for overdue requests
    overdue_requests = [r for r in context.resource_requests if r.needed_by and r.needed_by < today]
    if overdue_requests:
        warnings.append(f"{len(overdue_requests)} overdue requests in context")

    # Check for requests with no items
    empty_requests = [r for r in context.resource_requests if not r.items]
    if empty_requests:
        warnings.append(f"{len(empty_requests)} requests with no items")

    # Check for duplicate SKUs in batches
    sku_counts: dict[str, int] = {}
    for batch in context.inventory_batches:
        sku_counts[batch.sku] = sku_counts.get(batch.sku, 0) + 1
    duplicate_skus = [sku for sku, count in sku_counts.items() if count > 1]
    if duplicate_skus:
        warnings.append(f"Duplicate SKUs in batches: {', '.join(duplicate_skus)}")

    return warnings
