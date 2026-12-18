"""OR-Tools CP-SAT Optimization Solver.

This module implements the core optimization engine for allocation proposals.
It operates on immutable snapshots and never mutates domain models.
"""

from __future__ import annotations

from app.optimization.solver.model_builder import OptimizationModelBuilder
from app.optimization.solver.solver_service import CP_SATOptimizationService
from app.optimization.solver.types import (
    AllocationVariable,
    BatchEligibility,
    ObjectiveWeights,
    RequestEligibility,
    SolverConfig,
    SolverResult,
)

__all__ = [
    "AllocationVariable",
    "BatchEligibility",
    "CP_SATOptimizationService",
    "ObjectiveWeights",
    "OptimizationModelBuilder",
    "RequestEligibility",
    "SolverConfig",
    "SolverResult",
]
