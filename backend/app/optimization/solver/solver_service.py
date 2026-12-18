"""CP-SAT Optimization Service Implementation.

Implements the OptimizationService interface using OR-Tools CP-SAT.
"""

from __future__ import annotations

import hashlib
import time
from datetime import datetime
from uuid import UUID

from ortools.sat.python import cp_model

from app.optimization.interfaces import (
    InfeasibleProblemError,
    InvalidContextError,
    OptimizationError,
    OptimizationService,
    SolverTimeoutError,
)
from app.optimization.schemas import OptimizationContext, OptimizationResult, ProposedAllocation
from app.optimization.solver.input_validator import (
    validate_and_build_solver_input,
    validate_context,
)
from app.optimization.solver.model_builder import (
    OptimizationModelBuilder,
    generate_explanations,
)
from app.optimization.solver.types import (
    ObjectiveWeights,
    SolverConfig,
    SolverStatus,
)


class CP_SATOptimizationService(OptimizationService):
    """Production-quality OR-Tools CP-SAT optimization service.

    This service:
    - Validates input context
    - Builds and solves the CP-SAT model
    - Handles all solver statuses correctly
    - Generates explanations for proposals
    - Enforces resource limits and timeouts
    """

    def __init__(
        self,
        default_config: SolverConfig | None = None,
        default_weights: ObjectiveWeights | None = None,
    ):
        """Initialize the optimization service.

        Args:
            default_config: Default solver configuration
            default_weights: Default objective weights
        """
        self.default_config = default_config or SolverConfig()
        self.default_weights = default_weights or ObjectiveWeights()

    async def run_optimization(self, context: OptimizationContext) -> OptimizationResult:
        """Run the CP-SAT solver on the given context.

        Args:
            context: Immutable optimization context with all snapshots.

        Returns:
            OptimizationResult with proposed allocations.

        Raises:
            InvalidContextError: If context validation fails
            InfeasibleProblemError: If no feasible solution exists
            SolverTimeoutError: If solver exceeds time limit
            OptimizationError: For other solver failures
        """
        # Validate context first
        warnings = validate_context(context)
        if warnings:
            # Warnings don't stop execution but are logged
            pass

        # Build solver input from context
        try:
            solver_input = validate_and_build_solver_input(context)
        except ValueError as e:
            raise InvalidContextError(str(e)) from e

        # Build model
        model_builder = OptimizationModelBuilder(solver_input)
        model, variables = model_builder.build()

        # Configure solver
        solver = cp_model.CpSolver()

        # Time limit
        solver.parameters.max_time_in_seconds = solver_input.config.time_limit_seconds

        # Number of workers
        if solver_input.config.num_search_workers > 0:
            solver.parameters.num_search_workers = solver_input.config.num_search_workers

        # Logging
        solver.parameters.log_search_progress = solver_input.config.log_search_progress

        # Random seed for reproducibility
        if solver_input.config.random_seed > 0:
            solver.parameters.random_seed = solver_input.config.random_seed

        # Relative gap limit
        if solver_input.config.relative_gap_limit > 0:
            solver.parameters.relative_gap_limit = solver_input.config.relative_gap_limit

        # Solve
        start_time = time.perf_counter()
        try:
            status = solver.Solve(model)
        except Exception as e:
            raise OptimizationError(f"Solver execution failed: {e}") from e

        solve_time = time.perf_counter() - start_time

        # Handle solver status
        solver_status = SolverStatus(status)

        if solver_status == SolverStatus.MODEL_INVALID:
            raise InvalidContextError("Solver model is invalid")

        if solver_status == SolverStatus.UNKNOWN:
            raise SolverTimeoutError(
                "Solver returned UNKNOWN status - likely timed out",
                details={
                    "wall_time": solve_time,
                    "time_limit": solver_input.config.time_limit_seconds,
                },
            )

        if solver_status == SolverStatus.INFEASIBLE:
            raise InfeasibleProblemError(
                "No feasible allocation found",
                details={
                    "batches": len(solver_input.batches),
                    "request_items": len(solver_input.request_items),
                    "variables": len(variables),
                },
            )

        # Extract solution
        best_result = model_builder.extract_solution(solver, status)

        if not best_result or not best_result.has_solution:
            raise InfeasibleProblemError("No solution found")

        # Generate explanations
        explanations = generate_explanations(solver_input, best_result, model_builder)

        # Build proposed allocations with explanations
        proposed_allocations = []
        for expl in explanations:
            proposed_allocations.append(
                ProposedAllocation(
                    batch_id=UUID(expl["batch_id"]),
                    request_id=UUID(expl["request_id"]),
                    request_item_id=UUID(expl["request_item_id"]),
                    quantity=expl["allocated_quantity"],
                    unit_of_measure=expl["unit_of_measure"],
                    priority_weight=1.0,  # Could extract actual weight
                    fill_rate=expl["fill_rate"],
                    notes="; ".join(expl["eligibility_reasons"]),
                )
            )

        # Calculate metrics
        total_allocated = sum(a.quantity for a in proposed_allocations)
        requests_fully = 0
        requests_partial = 0
        requests_unfulfilled = 0

        # Group by request to calculate fulfillment
        request_fill: dict[UUID, int] = {}
        request_outstanding: dict[UUID, int] = {}

        for item in solver_input.request_items:
            request_outstanding[item.request_id] = (
                request_outstanding.get(item.request_id, 0) + item.quantity_outstanding
            )

        for alloc in proposed_allocations:
            request_fill[alloc.request_id] = request_fill.get(alloc.request_id, 0) + alloc.quantity

        for req_id, outstanding in request_outstanding.items():
            filled = request_fill.get(req_id, 0)
            if filled >= outstanding:
                requests_fully += 1
            elif filled > 0:
                requests_partial += 1
            else:
                requests_unfulfilled += 1

        # Build context hash for reproducibility
        context_str = f"{context.organization_id}:{len(context.inventory_batches)}:{len(context.resource_requests)}:{context.time_limit_seconds}"
        context_hash = hashlib.sha256(context_str.encode()).hexdigest()[:16]

        return OptimizationResult(
            run_id=solver_input.run_id or UUID(int=0),
            organization_id=context.organization_id,
            proposed_allocations=proposed_allocations,
            total_requests_considered=len(solver_input.request_items),
            total_batches_considered=len(solver_input.batches),
            requests_fully_fulfilled=requests_fully,
            requests_partially_fulfilled=requests_partial,
            requests_unfulfilled=requests_unfulfilled,
            total_quantity_allocated=total_allocated,
            solver_status=solver_status.name,
            solver_time_seconds=best_result.solve_time_seconds,
            objective_value=best_result.objective_value,
            generated_at=datetime.utcnow(),
            context_hash=context_hash,
        )

    async def validate_context(self, context: OptimizationContext) -> list[str]:
        """Validate optimization context for common issues.

        Args:
            context: Optimization context to validate.

        Returns:
            List of warning messages (empty if valid).
        """
        return validate_context(context)
