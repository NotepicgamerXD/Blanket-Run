"""Optimization Service - Integration Layer.

Implements the OptimizationService interface using the CP-SAT solver.
This is the main entry point for the optimization module.
"""

from __future__ import annotations

from app.optimization.interfaces import (
    OptimizationService,
)
from app.optimization.schemas import OptimizationContext, OptimizationResult
from app.optimization.solver.solver_service import CP_SATOptimizationService
from app.optimization.solver.types import ObjectiveWeights, SolverConfig


class OptimizationServiceImpl(OptimizationService):
    """Production optimization service implementation.

    This class bridges the API layer (OptimizationService interface)
    with the solver implementation (CP_SATOptimizationService).
    """

    def __init__(
        self,
        solver_config: SolverConfig | None = None,
        objective_weights: ObjectiveWeights | None = None,
    ):
        """Initialize the optimization service.

        Args:
            solver_config: Solver configuration (time limits, workers, etc.)
            objective_weights: Objective function weights
        """
        self._solver = CP_SATOptimizationService(
            default_config=solver_config,
            default_weights=objective_weights,
        )

    async def run_optimization(self, context: OptimizationContext) -> OptimizationResult:
        """Run optimization on the given context.

        Args:
            context: Complete optimization context with inventory and request snapshots.

        Returns:
            OptimizationResult with proposed allocations.

        Raises:
            InvalidContextError: If context is invalid
            InfeasibleProblemError: If no feasible solution exists
            SolverTimeoutError: If solver times out
            OptimizationError: For other failures
        """
        return await self._solver.run_optimization(context)

    async def validate_context(self, context: OptimizationContext) -> list[str]:
        """Validate optimization context for common issues.

        Args:
            context: Optimization context to validate.

        Returns:
            List of warning messages (empty if valid).
        """
        return await self._solver.validate_context(context)


# ═══════════════════════════════════════════════════════════════════════
# Dependency Injection Factory
# ═══════════════════════════════════════════════════════════════════════


def create_optimization_service(
    solver_config: SolverConfig | None = None,
    objective_weights: ObjectiveWeights | None = None,
) -> OptimizationServiceImpl:
    """Factory function for creating optimization service.

    This is used for dependency injection in FastAPI routes.
    """
    return OptimizationServiceImpl(
        solver_config=solver_config,
        objective_weights=objective_weights,
    )


# ═══════════════════════════════════════════════════════════════════════
# Default Configuration (can be overridden via environment)
# ═══════════════════════════════════════════════════════════════════════


def get_default_solver_config() -> SolverConfig:
    """Get default solver configuration from environment or defaults."""
    # In production, these could come from settings
    return SolverConfig(
        time_limit_seconds=30.0,
        num_search_workers=0,  # Auto
        log_search_progress=False,
        random_seed=0,
        max_solutions=10,
        relative_gap_limit=0.01,
        enable_probing=True,
        max_num_batches=500,
        max_num_requests=200,
    )


def get_default_objective_weights() -> ObjectiveWeights:
    """Get default objective weights."""
    return ObjectiveWeights(
        priority_weight=10.0,
        urgency_weight=5.0,
        fairness_weight=2.0,
        expiry_weight=3.0,
        proximity_weight=1.0,
        fill_rate_weight=8.0,
    )
