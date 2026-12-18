"""Core type definitions for the CP-SAT solver.

These types are internal to the solver and decoupled from API DTOs.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import IntEnum
from typing import Any
from uuid import UUID

from ortools.sat.python import cp_model


class SolverStatus(IntEnum):
    """OR-Tools CP-SAT solver status codes."""

    UNKNOWN = 0
    MODEL_INVALID = 1
    FEASIBLE = 2
    INFEASIBLE = 3
    OPTIMAL = 4

    @property
    def is_feasible(self) -> bool:
        return self in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)

    @property
    def is_optimal(self) -> bool:
        return self == SolverStatus.OPTIMAL

    @property
    def has_solution(self) -> bool:
        return self not in (SolverStatus.INFEASIBLE, SolverStatus.MODEL_INVALID)


@dataclass(frozen=True, slots=True)
class BatchEligibility:
    """Eligibility determination for an inventory batch."""

    batch_id: UUID
    eligible: bool
    reason: str | None = None
    available_quantity: int = 0


@dataclass(frozen=True, slots=True)
class RequestEligibility:
    """Eligibility determination for a request item."""

    request_id: UUID
    request_item_id: UUID
    eligible: bool
    reason: str | None = None
    outstanding_quantity: int = 0


@dataclass(frozen=True, slots=True)
class AllocationVariable:
    """Represents a decision variable for batch-to-request-item allocation.

    Attributes:
        batch_id: Inventory batch identifier
        request_item_id: Request item identifier
        var: OR-Tools integer variable (quantity to allocate)
        max_quantity: Upper bound for this allocation
    """

    batch_id: UUID
    request_item_id: UUID
    var: cp_model.IntVar
    max_quantity: int


@dataclass(frozen=True, slots=True)
class ObjectiveWeights:
    """Configurable weights for soft objective terms.

    All weights should be non-negative. The solver normalizes or scales
    these weights to prevent accidental dominance.

    Mathematical interpretation:
    - priority_weight: Linear weight for request priority (higher = more important)
    - urgency_weight: Linear weight for time urgency (days until needed_by)
    - fairness_weight: Quadratic penalty for allocation disparity across requests
    - expiry_weight: Linear weight for near-expiry inventory utilization
    - proximity_weight: Linear weight for location proximity (if enabled)
    - fill_rate_weight: Linear weight for maximizing fill rate per request
    """

    priority_weight: float = 10.0
    urgency_weight: float = 5.0
    fairness_weight: float = 2.0
    expiry_weight: float = 3.0
    proximity_weight: float = 1.0
    fill_rate_weight: float = 8.0

    def validate(self) -> list[str]:
        """Validate weight configuration."""
        errors = []
        for name, value in self.__dict__.items():
            if value < 0:
                errors.append(f"{name} must be non-negative, got {value}")
        return errors


@dataclass(frozen=True, slots=True)
class SolverConfig:
    """Solver execution configuration.

    Attributes:
        time_limit_seconds: Maximum wall-clock time for solver
        num_search_workers: Number of parallel search workers (0 = auto)
        log_search_progress: Whether to log solver progress
        random_seed: Random seed for reproducibility (0 = random)
        max_solutions: Maximum number of solutions to enumerate
        relative_gap_limit: Relative optimality gap for early termination
        enable_probing: Enable CP-SAT probing
        max_num_batches: Maximum batches to include (0 = no limit)
        max_num_requests: Maximum requests to include (0 = no limit)
    """

    time_limit_seconds: float = 30.0
    num_search_workers: int = 0
    log_search_progress: bool = False
    random_seed: int = 0
    max_solutions: int = 10
    relative_gap_limit: float = 0.01
    enable_probing: bool = True
    max_num_batches: int = 0
    max_num_requests: int = 0

    MAX_TIME_LIMIT_SECONDS = 300

    def validate(self) -> list[str]:
        """Validate solver configuration."""
        errors = []
        if self.time_limit_seconds <= 0:
            errors.append("time_limit_seconds must be positive")
        if self.time_limit_seconds > self.MAX_TIME_LIMIT_SECONDS:
            errors.append(f"time_limit_seconds cannot exceed {self.MAX_TIME_LIMIT_SECONDS}")
        if self.num_search_workers < 0:
            errors.append("num_search_workers cannot be negative")
        if self.relative_gap_limit < 0 or self.relative_gap_limit > 1:
            errors.append("relative_gap_limit must be in [0, 1]")
        if self.max_solutions <= 0:
            errors.append("max_solutions must be positive")
        if self.max_num_batches < 0:
            errors.append("max_num_batches cannot be negative")
        if self.max_num_requests < 0:
            errors.append("max_num_requests cannot be negative")
        return errors


@dataclass(frozen=True, slots=True)
class SolverResult:
    """Complete solver execution result.

    Attributes:
        status: Solver termination status
        objective_value: Objective function value (None if no solution)
        best_bound: Best known bound (for OPTIMAL/FEASIBLE)
        solve_time_seconds: Wall-clock time spent solving
        allocations: List of (batch_id, request_item_id, quantity) tuples
        metrics: Additional solver metrics
        warnings: Non-fatal warnings during solving
    """

    status: SolverStatus
    objective_value: float | None
    best_bound: float | None
    solve_time_seconds: float
    allocations: list[tuple[UUID, UUID, int]]
    metrics: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_optimal(self) -> bool:
        return self.status == SolverStatus.OPTIMAL

    @property
    def is_feasible(self) -> bool:
        return self.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)

    @property
    def has_solution(self) -> bool:
        return self.status not in (SolverStatus.INFEASIBLE, SolverStatus.MODEL_INVALID)


@dataclass(frozen=True, slots=True)
class CompatibilityMatrix:
    """Pre-computed compatibility between batches and request items.

    This avoids repeated compatibility checks during model construction.
    """

    # batch_id -> request_item_id -> (compatible: bool, reason: str | None, conversion_factor: float)
    compatibility: Mapping[UUID, Mapping[UUID, tuple[bool, str | None, float]]] = field(
        default_factory=dict
    )

    def is_compatible(self, batch_id: UUID, request_item_id: UUID) -> tuple[bool, str | None]:
        """Check if batch and request item are compatible."""
        batch_map = self.compatibility.get(batch_id)
        if batch_map is None:
            return False, "Batch not in compatibility matrix"
        result = batch_map.get(request_item_id)
        if result is None:
            return False, "Request item not in compatibility matrix for batch"
        # Return only compatible and reason, ignore conversion_factor
        return result[0], result[1]

    def get_conversion_factor(self, batch_id: UUID, request_item_id: UUID) -> float:
        """Get unit conversion factor: 1 batch_unit = factor request_item_units."""
        batch_map = self.compatibility.get(batch_id)
        if batch_map is None:
            return 1.0
        result = batch_map.get(request_item_id)
        if result is None:
            return 1.0
        return result[2]


@dataclass(frozen=True, slots=True)
class SolverInput:
    """Validated and pre-processed input for the solver.

    This separates input validation from model construction.
    """

    organization_id: UUID
    batches: list[BatchData]
    request_items: list[RequestItemData]
    config: SolverConfig
    weights: ObjectiveWeights
    compatibility: CompatibilityMatrix
    run_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class BatchData:
    """Processed inventory batch data for solver."""

    id: UUID
    sku: str
    name: str
    category: str | None
    unit_of_measure: str
    quantity_available: int
    expiration_date: date | None
    location: str | None
    received_date: date
    metadata: Mapping[str, Any]
    eligible: bool
    eligibility_reason: str | None = None
    # Conversion factor to base unit (request item's unit)
    # 1 batch_unit = unit_conversion_factor request_item_units
    unit_conversion_factor: float = 1.0


@dataclass(frozen=True, slots=True)
class RequestItemData:
    """Processed request item data for solver."""

    id: UUID
    request_id: UUID
    request_number: str
    sku: str
    name: str
    category: str | None
    unit_of_measure: str
    quantity_outstanding: int
    priority: int  # Numeric priority (1=LOW, 5=EMERGENCY)
    needed_by: date | None
    delivery_location: str | None
    specifications: Mapping[str, Any]
    eligible: bool
    eligibility_reason: str | None = None
    # Conversion factor from batch unit to this item's unit
    unit_conversion_factor: float = 1.0
