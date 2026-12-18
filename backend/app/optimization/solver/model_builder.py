"""CP-SAT Model Builder for allocation optimization.

Constructs the optimization model from validated solver input.
Separates constraint construction, objective construction, and variable creation.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from ortools.sat.python import cp_model

from app.optimization.solver.objective_scaling import (
    OBJECTIVE_SCALE_FACTOR,
    ScaledWeights,
    scale_objective_coefficient,
    scale_objective_coefficient_div,
    validate_objective_bounds,
)
from app.optimization.solver.types import (
    AllocationVariable,
    BatchData,
    RequestItemData,
    SolverInput,
    SolverResult,
    SolverStatus,
)

# ═══════════════════════════════════════════════════════════════════════
# Model Builder
# ═══════════════════════════════════════════════════════════════════════


class OptimizationModelBuilder:
    """Builds CP-SAT model from solver input.

    This class handles:
    1. Decision variable creation
    2. Hard constraint construction
    3. Objective function construction
    4. Solution extraction
    """

    def __init__(self, solver_input: SolverInput):
        self.input = solver_input
        self.model = cp_model.CpModel()
        self.variables: dict[tuple[UUID, UUID], AllocationVariable] = {}
        self._batch_index: dict[UUID, BatchData] = {b.id: b for b in solver_input.batches}
        self._item_index: dict[UUID, RequestItemData] = {
            item.id: item for item in solver_input.request_items
        }

    def build(self) -> tuple[cp_model.CpModel, dict[tuple[UUID, UUID], AllocationVariable]]:
        """Build the complete optimization model.

        Returns:
            Tuple of (model, allocation_variables)
        """
        self._create_variables()
        self._add_hard_constraints()
        self._add_objective()
        return self.model, self.variables

    # ══════════════════════════════════════════════════════════════════════
    # Variable Creation
    # ══════════════════════════════════════════════════════════════════════

    def _create_variables(self) -> None:
        """Create integer decision variables for each compatible batch-item pair.

        Variables represent allocation quantity in BATCH units.
        Max allocation is constrained by both batch availability and request outstanding,
        with proper unit conversion.
        """
        for batch in self.input.batches:
            for item in self.input.request_items:
                # Check compatibility
                compatible, _ = self.input.compatibility.is_compatible(batch.id, item.id)
                if not compatible:
                    continue

                # Get unit conversion factor: 1 batch_unit = factor item_units
                conversion_factor = self.input.compatibility.get_conversion_factor(
                    batch.id, item.id
                )
                if conversion_factor <= 0:
                    conversion_factor = 1.0

                # Max allocation in batch units = min(batch_available, item_outstanding / conversion_factor)
                # item.quantity_outstanding is in item units, convert to batch units
                max_qty_from_batch = batch.quantity_available
                max_qty_from_item = int(item.quantity_outstanding / conversion_factor)
                max_qty = min(max_qty_from_batch, max_qty_from_item)

                if max_qty <= 0:
                    continue

                # Create integer variable: 0 to max_qty (in batch units)
                var_name = f"alloc_{batch.id}_{item.id}"
                var = self.model.NewIntVar(0, max_qty, var_name)

                self.variables[(batch.id, item.id)] = AllocationVariable(
                    batch_id=batch.id,
                    request_item_id=item.id,
                    var=var,
                    max_quantity=max_qty,
                )

    # ═══════════════════════════════════════════════════════════════════════
    # Hard Constraints
    # ═══════════════════════════════════════════════════════════════════════

    def _add_hard_constraints(self) -> None:
        """Add all hard constraints to the model."""
        self._add_inventory_availability_constraints()
        self._add_request_fulfillment_constraints()
        self._add_unit_consistency_constraints()

    def _add_inventory_availability_constraints(self) -> None:
        """Constraint: Sum of allocations from a batch <= available quantity (in batch units)."""
        for batch in self.input.batches:
            batch_vars = [av.var for (b_id, i_id), av in self.variables.items() if b_id == batch.id]
            if batch_vars:
                self.model.Add(sum(batch_vars) <= batch.quantity_available)

    def _add_request_fulfillment_constraints(self) -> None:
        """Constraint: Sum of allocations to a request item <= outstanding quantity (in item units).

        Variables are in batch units, so we convert using the unit conversion factor:
        sum(alloc * conversion_factor) <= item.quantity_outstanding
        """
        for item in self.input.request_items:
            item_vars = []
            for (b_id, i_id), av in self.variables.items():
                if i_id == item.id:
                    batch = next((b for b in self.input.batches if b.id == b_id), None)
                    if batch:
                        conversion_factor = self.input.compatibility.get_conversion_factor(
                            b_id, i_id
                        )
                        if conversion_factor <= 0:
                            conversion_factor = 1.0
                        # Convert batch units to item units
                        item_vars.append(av.var * int(conversion_factor))
            if item_vars:
                self.model.Add(sum(item_vars) <= item.quantity_outstanding)

    def _add_unit_consistency_constraints(self) -> None:
        """Unit consistency is enforced via conversion factors in constraints and variable bounds.

        All decision variables represent quantities in batch units.
        Constraints convert to item units where needed using the conversion factor.
        """
        # No additional constraints needed; conversions are embedded in fulfillment constraints
        pass

    # ═══════════════════════════════════════════════════════════════════════
    # Objective Function
    # ═══════════════════════════════════════════════════════════════════════

    def _add_objective(self) -> None:
        """Build the objective function from weighted soft terms with integer scaling.

        CP-SAT requires integer coefficients. All float weights are scaled by
        OBJECTIVE_SCALE_FACTOR (1000) to integer coefficients with overflow protection.

        The objective maximizes a weighted sum of:
        1. Priority-weighted allocations (linear in priority level)
        2. Urgency-weighted allocations (sooner needed_by = higher weight, capped)
        3. Normalized fill rate maximization (per request item, weighted by 1/outstanding)
        4. Near-expiry inventory utilization (safe: considers delivery time & min shelf life)
        6. Fairness: fulfillment ratio equalization (not size-based)
        7. Proximity (if location data available, binary same-location bonus)
        """
        # Convert float weights to scaled integers
        scaled_weights = ScaledWeights.from_objective_weights(self.input.weights)

        # Validate objective bounds won't overflow
        validate_objective_bounds(self.variables, scaled_weights)

        objective_terms: list[cp_model.LinearExpr] = []

        # 1. Priority-weighted allocations: Σ(alloc_qty × priority_level) × weight
        if scaled_weights.priority_weight > 0:
            priority_terms = []
            for (b_id, i_id), av in self.variables.items():
                item = self._item_index.get(i_id)
                if item:
                    coeff = scale_objective_coefficient(
                        item.priority, scaled_weights.priority_weight
                    )
                    if coeff > 0:
                        priority_terms.append(av.var * coeff)
            if priority_terms:
                objective_terms.append(sum(priority_terms))

        # 2. Urgency-weighted allocations: Σ(alloc_qty × urgency_factor) × weight
        # urgency_factor = max(1, 31 - days_until_needed) capped at 30 for items needed within 30 days
        if scaled_weights.urgency_weight > 0:
            urgency_terms = []
            today = date.today()
            for (b_id, i_id), av in self.variables.items():
                item = self._item_index.get(i_id)
                if item and item.needed_by:
                    days_until = (item.needed_by - today).days
                    if days_until <= 30 and days_until >= 0:
                        # Linear urgency: 31 for today, 1 for 30 days out
                        urgency_factor = 31 - days_until
                        coeff = scale_objective_coefficient(
                            urgency_factor, scaled_weights.urgency_weight
                        )
                        if coeff > 0:
                            urgency_terms.append(av.var * coeff)
            if urgency_terms:
                objective_terms.append(sum(urgency_terms))

        # 3. Normalized fill rate maximization: Σ(alloc_qty / outstanding) × weight
        # Since CP-SAT doesn't support division, we use integer scaling:
        # Σ(alloc_qty × fill_rate_scale / outstanding) where fill_rate_scale = 1000
        FILL_RATE_SCALE = OBJECTIVE_SCALE_FACTOR  # 1000 for 3 decimal places
        if scaled_weights.fill_rate_weight > 0:
            fill_rate_terms = []
            for item in self.input.request_items:
                item_vars = [
                    av.var for (b_id, i_id), av in self.variables.items() if i_id == item.id
                ]
                if item_vars and item.quantity_outstanding > 0:
                    # Scale coefficient by 1/outstanding using integer division approximation
                    scale_coeff = scale_objective_coefficient_div(
                        FILL_RATE_SCALE * scaled_weights.fill_rate_weight, item.quantity_outstanding
                    )
                    if scale_coeff > 0:
                        for var in item_vars:
                            fill_rate_terms.append(var * scale_coeff)
            if fill_rate_terms:
                objective_terms.append(sum(fill_rate_terms))

        # 4. Near-expiry inventory utilization (SAFE)
        # Only reward if: (a) expiring within NEAR_EXPIRY_DAYS, (b) can be delivered before expiry,
        # (c) minimum remaining shelf life after delivery > MIN_REMAINING_SHELF_LIFE
        NEAR_EXPIRY_DAYS = 30
        MIN_REMAINING_SHELF_LIFE = 2  # days after delivery
        if scaled_weights.expiry_weight > 0:
            expiry_terms = []
            today = date.today()
            for (b_id, i_id), av in self.variables.items():
                batch = next((b for b in self.input.batches if b.id == b_id), None)
                item = self._item_index.get(i_id)
                if batch and batch.expiration_date and item and item.needed_by:
                    days_until_expiry = (batch.expiration_date - today).days
                    days_until_needed = (item.needed_by - today).days

                    # Check if batch is near expiry
                    if 0 <= days_until_expiry <= NEAR_EXPIRY_DAYS:
                        # Check if can deliver before expiry with minimum shelf life
                        # Assume delivery takes up to days_until_needed days
                        estimated_delivery_day = max(days_until_needed, 0)
                        remaining_shelf_life = days_until_expiry - estimated_delivery_day

                        if remaining_shelf_life >= MIN_REMAINING_SHELF_LIFE:
                            # Weight by urgency of expiry (sooner expiry = higher weight)
                            expiry_urgency = NEAR_EXPIRY_DAYS + 1 - days_until_expiry
                            coeff = scale_objective_coefficient(
                                expiry_urgency, scaled_weights.expiry_weight
                            )
                            if coeff > 0:
                                expiry_terms.append(av.var * coeff)
            if expiry_terms:
                objective_terms.append(sum(expiry_terms))

        # 5. Fairness: Fulfillment ratio equalization
        # Instead of favoring small requests, we maximize the minimum fulfillment ratio.
        # Approximation: for each request, add term proportional to (allocation / outstanding)
        # Using integer scaling to approximate ratio.
        if scaled_weights.fairness_weight > 0:
            fairness_terms = self._build_fairness_terms(scaled_weights)
            if fairness_terms:
                objective_terms.extend(fairness_terms)

        # 6. Proximity (binary: same location = bonus)
        if scaled_weights.proximity_weight > 0:
            proximity_terms = self._build_proximity_terms(scaled_weights)
            if proximity_terms:
                objective_terms.extend(proximity_terms)

        if objective_terms:
            self.model.Maximize(sum(objective_terms))
        else:
            # Fallback: maximize total allocated quantity
            all_vars = [av.var for av in self.variables.values()]
            if all_vars:
                self.model.Maximize(sum(all_vars))

    def _build_fairness_terms(self, scaled_weights: ScaledWeights) -> list[cp_model.LinearExpr]:
        """Build fairness objective terms: fulfillment ratio equalization.

        Strategy: For each request, maximize its fulfillment ratio (allocated / outstanding).
        Since CP-SAT doesn't support division, we approximate by:
        - For each request, sum allocations scaled by 1/outstanding
        - This equalizes the marginal benefit per unit across requests of different sizes

        This does NOT favor small requests; it equalizes the marginal fill-rate benefit.
        """
        terms = []
        request_vars: dict[UUID, list[tuple[cp_model.IntVar, int]]] = {}

        # Group variables by request with their outstanding quantities
        for (b_id, i_id), av in self.variables.items():
            item = self._item_index.get(i_id)
            if item:
                request_vars.setdefault(item.request_id, []).append(
                    (av.var, item.quantity_outstanding)
                )

        FILL_RATE_SCALE = OBJECTIVE_SCALE_FACTOR

        for request_id, var_list in request_vars.items():
            if not var_list:
                continue

            # Calculate total outstanding for this request
            request_items = [i for i in self.input.request_items if i.request_id == request_id]
            total_outstanding = sum(i.quantity_outstanding for i in request_items)
            if total_outstanding == 0:
                continue

            # For each item in this request, add its allocation scaled by fill_rate_scale / item_outstanding
            for var, item_outstanding in var_list:
                scale_coeff = scale_objective_coefficient_div(
                    FILL_RATE_SCALE * scaled_weights.fairness_weight, item_outstanding
                )
                if scale_coeff > 0:
                    terms.append(var * scale_coeff)

        return terms

    def _build_proximity_terms(self, scaled_weights: ScaledWeights) -> list[cp_model.LinearExpr]:
        """Build proximity objective terms: binary same-location bonus.

        If both batch location and request delivery location are available,
        add weight for same-location allocations only.
        """
        terms = []
        location_pairs: dict[tuple[str | None, str | None], int] = {}

        for (b_id, i_id), av in self.variables.items():
            batch = next((b for b in self.input.batches if b.id == b_id), None)
            item = self._item_index.get(i_id)

            if not batch or not item:
                continue

            batch_loc = batch.location
            request_loc = item.delivery_location

            if not batch_loc or not request_loc:
                continue

            key = (batch_loc, request_loc)
            if key not in location_pairs:
                # Binary: same location = 1, different = 0
                location_pairs[key] = 1 if batch_loc == request_loc else 0

            proximity_score = location_pairs[key]
            if proximity_score > 0:
                coeff = scale_objective_coefficient(1, scaled_weights.proximity_weight)
                if coeff > 0:
                    terms.append(av.var * coeff)

        return terms

    # ═══════════════════════════════════════════════════════════════════════
    # Solution Extraction
    # ═══════════════════════════════════════════════════════════════════════

    def extract_solution(
        self,
        solver: cp_model.CpSolver,
        status: int,
    ) -> SolverResult:
        """Extract solution from solved model.

        Args:
            solver: Solved CP-SAT solver instance
            status: Solver status code

        Returns:
            SolverResult with allocations and metrics
        """
        solver_status = SolverStatus(status)
        allocations: list[tuple[UUID, UUID, int]] = []

        if solver_status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
            for (batch_id, item_id), av in self.variables.items():
                value = solver.Value(av.var)
                if value > 0:
                    allocations.append((batch_id, item_id, value))

        # Calculate metrics
        total_allocated = sum(qty for _, _, qty in allocations)
        batches_used = len({b_id for b_id, _, _ in allocations})
        items_fulfilled = len({i_id for _, i_id, _ in allocations})

        metrics = {
            "num_variables": len(self.variables),
            "num_constraints": len(self.model.Proto().constraints),
            "batches_used": batches_used,
            "items_fulfilled": items_fulfilled,
            "total_allocated": total_allocated,
            "objective_value": solver.ObjectiveValue() if solver_status.is_feasible else None,
            "best_bound": solver.BestObjectiveBound() if solver_status.is_feasible else None,
        }

        return SolverResult(
            status=solver_status,
            objective_value=solver.ObjectiveValue() if solver_status.is_feasible else None,
            best_bound=solver.BestObjectiveBound() if solver_status.is_feasible else None,
            solve_time_seconds=solver.WallTime(),
            allocations=allocations,
            metrics=metrics,
        )


# ═══════════════════════════════════════════════════════════════════════
# Explanation Generation
# ═══════════════════════════════════════════════════════════════════════


def generate_explanations(
    solver_input: SolverInput,
    solver_result: SolverResult,
    model_builder: OptimizationModelBuilder,
) -> list[dict[str, Any]]:
    """Generate human-readable explanations for each proposed allocation.

    Args:
        solver_input: Original solver input
        solver_result: Result from solver
        model_builder: Model builder used (for variable access)

    Returns:
        List of explanation dictionaries, one per allocation
    """
    explanations = []

    # Build lookup maps
    batch_map = {b.id: b for b in solver_input.batches}
    item_map = {i.id: i for i in solver_input.request_items}

    # Calculate per-request fill rates for context
    request_fill_rates: dict[UUID, float] = {}
    request_total_outstanding: dict[UUID, int] = {}
    request_allocated: dict[UUID, int] = {}

    for batch_id, item_id, qty in solver_result.allocations:
        item = item_map.get(item_id)
        if item:
            request_total_outstanding[item.request_id] = (
                request_total_outstanding.get(item.request_id, 0) + item.quantity_outstanding
            )
            request_allocated[item.request_id] = request_allocated.get(item.request_id, 0) + qty

    for req_id in request_total_outstanding:
        if request_total_outstanding[req_id] > 0:
            request_fill_rates[req_id] = (
                request_allocated.get(req_id, 0) / request_total_outstanding[req_id]
            )

    for batch_id, item_id, qty in solver_result.allocations:
        batch = batch_map.get(batch_id)
        item = item_map.get(item_id)

        if not batch or not item:
            continue

        # Determine why this batch was selected
        reasons = []

        # Eligibility
        compatible, _compat_reason = solver_input.compatibility.is_compatible(batch_id, item_id)
        if compatible:
            reasons.append("Compatible SKU, category, and unit of measure")

        # Inventory availability
        reasons.append(f"Batch has {batch.quantity_available} units available")

        # Request need
        reasons.append(f"Request item needs {item.quantity_outstanding} units")

        # Priority
        priority_names = {1: "LOW", 2: "NORMAL", 3: "HIGH", 4: "URGENT", 5: "EMERGENCY"}
        priority_name = priority_names.get(item.priority, "UNKNOWN")
        reasons.append(f"Request priority: {priority_name}")

        # Urgency
        if item.needed_by:
            days_until = (item.needed_by - date.today()).days
            if days_until <= 7:
                reasons.append(f"Urgent: needed in {days_until} days")
            elif days_until <= 30:
                reasons.append(f"Needed by {item.needed_by} ({days_until} days)")

        # Expiry
        if batch.expiration_date:
            days_until_expiry = (batch.expiration_date - date.today()).days
            if 0 <= days_until_expiry <= 30:
                reasons.append(f"Near expiry: {days_until_expiry} days remaining")

        # Fairness context
        fill_rate = request_fill_rates.get(item.request_id, 0.0)
        if fill_rate > 0:
            reasons.append(
                f"Contributes to {fill_rate:.1%} fill rate for request {item.request_number}"
            )

        # Objective contribution (approximate)
        obj_contributions = []
        if solver_input.weights.priority_weight > 0:
            obj_contributions.append(f"Priority weight ×{item.priority}")
        if solver_input.weights.fill_rate_weight > 0:
            obj_contributions.append("Fill rate maximization")
        if solver_input.weights.expiry_weight > 0 and batch.expiration_date:
            days_until_expiry = (batch.expiration_date - date.today()).days
            if 0 <= days_until_expiry <= 30:
                obj_contributions.append(
                    f"Expiry utilization (expires in {days_until_expiry} days)"
                )

        explanations.append(
            {
                "batch_id": str(batch_id),
                "batch_sku": batch.sku,
                "batch_name": batch.name,
                "request_id": str(item.request_id),
                "request_number": item.request_number,
                "request_item_id": str(item_id),
                "request_item_name": item.name,
                "allocated_quantity": qty,
                "unit_of_measure": batch.unit_of_measure,
                "fill_rate": qty / item.quantity_outstanding
                if item.quantity_outstanding > 0
                else 0.0,
                "eligibility_reasons": reasons,
                "objective_contributions": obj_contributions,
                "expiry_consideration": (
                    f"Batch expires in {(batch.expiration_date - date.today()).days} days"
                    if batch.expiration_date
                    else "No expiry date"
                ),
                "constraints_satisfied": [
                    "Inventory availability",
                    "Request outstanding quantity",
                    "Unit compatibility",
                    "SKU/category match",
                ],
            }
        )

    return explanations


def generate_exclusion_reasons(
    solver_input: SolverInput,
) -> list[dict[str, Any]]:
    """Generate reasons for excluded batch-item pairs (for debugging).

    Returns summary of why certain pairs were not considered.
    """
    exclusions = []
    for batch in solver_input.batches:
        for item in solver_input.request_items:
            compatible, reason = solver_input.compatibility.is_compatible(batch.id, item.id)
            if not compatible:
                exclusions.append(
                    {
                        "batch_id": str(batch.id),
                        "batch_sku": batch.sku,
                        "request_item_id": str(item.id),
                        "request_item_sku": item.sku,
                        "reason": reason,
                    }
                )
    return exclusions
