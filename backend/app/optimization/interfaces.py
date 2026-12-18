"""Optimization Integration Interfaces.

Repository and service protocols for dependency injection.
Implementations will be provided by the shared domain layer (Rudra).
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Sequence
from datetime import date
from typing import Any, Protocol
from uuid import UUID

from app.optimization.schemas import (
    InventoryBatchSnapshot,
    OptimizationContext,
    OptimizationResult,
    OptimizationRunRequest,
    ResourceRequestSnapshot,
)

# ═══════════════════════════════════════════════════════════════════════
# Snapshot Builder Interface
# ═══════════════════════════════════════════════════════════════════════


class SnapshotBuilder(Protocol):
    """Builds optimization snapshots from shared domain models.

    This interface abstracts the conversion from Rudra's ORM models
    to the optimizer's immutable DTOs.
    """

    @abstractmethod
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
        ...

    @abstractmethod
    async def build_request_snapshots(
        self,
        org_id: UUID,
        *,
        statuses: Sequence[str] | None = None,
        priorities: Sequence[str] | None = None,
        needed_by_before: date | None = None,
    ) -> Sequence[ResourceRequestSnapshot]:
        """Build request snapshots with their items for optimization."""
        ...

    @abstractmethod
    async def build_optimization_context(
        self,
        org_id: UUID,
        run_request: OptimizationRunRequest,
    ) -> OptimizationContext:
        """Build complete optimization context from run request."""
        ...


# ═══════════════════════════════════════════════════════════════════════
# Optimization Service Interface
# ═══════════════════════════════════════════════════════════════════════


class OptimizationService(Protocol):
    """Core optimization service - stateless, testable."""

    @abstractmethod
    async def run_optimization(
        self,
        context: OptimizationContext,
    ) -> OptimizationResult:
        """Run the CP-SAT solver on the given context.

        Args:
            context: Immutable optimization context with all snapshots.

        Returns:
            OptimizationResult with proposed allocations.

        Raises:
            OptimizationError: If solver fails or times out.
        """
        ...

    @abstractmethod
    async def validate_context(self, context: OptimizationContext) -> list[str]:
        """Validate optimization context for common issues.

        Returns:
            List of warning messages (empty if valid).
        """
        ...


# ═══════════════════════════════════════════════════════════════════════
# Persistence Interfaces (for optimization runs)
# ═══════════════════════════════════════════════════════════════════════


class OptimizationRunRepository(Protocol):
    """Repository for persisting optimization runs and proposals."""

    @abstractmethod
    async def create_run(
        self,
        org_id: UUID,
        context: OptimizationContext,
        triggered_by: UUID,
    ) -> UUID:
        """Create a new optimization run record. Returns run_id."""
        ...

    @abstractmethod
    async def update_run_result(
        self,
        run_id: UUID,
        result: OptimizationResult,
        status: str,
    ) -> None:
        """Update run with solver results."""
        ...

    @abstractmethod
    async def get_run(self, org_id: UUID, run_id: UUID) -> dict[str, Any] | None:
        """Get optimization run by ID."""
        ...

    @abstractmethod
    async def list_runs(
        self,
        org_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List optimization runs for organization."""
        ...


class ProposedAllocationRepository(Protocol):
    """Repository for proposed allocations (pre-approval)."""

    @abstractmethod
    async def create_proposals(
        self,
        run_id: UUID,
        allocations: list[dict[str, Any]],
    ) -> list[UUID]:
        """Create proposed allocation records. Returns proposal IDs."""
        ...

    @abstractmethod
    async def get_proposals_for_run(self, run_id: UUID) -> list[dict[str, Any]]:
        """Get all proposals for an optimization run."""
        ...

    @abstractmethod
    async def get_proposal(self, org_id: UUID, proposal_id: UUID) -> dict[str, Any] | None:
        """Get a specific proposal."""
        ...


# ═══════════════════════════════════════════════════════════════════════
# Revalidation Interface (for approval flow)
# ═══════════════════════════════════════════════════════════════════════


class RevalidationService(Protocol):
    """Service for revalidating proposals before approval.

    Ensures inventory, requests, and permissions are still valid
    at the moment of human approval.
    """

    @abstractmethod
    async def revalidate_proposal(
        self,
        org_id: UUID,
        proposal_id: UUID,
        *,
        requested_by: UUID,
    ) -> tuple[bool, list[str]]:
        """Revalidate a proposal before approval.

        Returns:
            Tuple of (is_valid, list_of_issues).
        """
        ...

    @abstractmethod
    async def revalidate_batch_availability(
        self,
        org_id: UUID,
        batch_id: UUID,
        requested_quantity: int,
    ) -> tuple[bool, int]:
        """Check if batch still has sufficient available quantity.

        Returns:
            Tuple of (is_available, current_available_quantity).
        """
        ...

    @abstractmethod
    async def revalidate_request_eligibility(
        self,
        org_id: UUID,
        request_id: UUID,
    ) -> tuple[bool, list[str]]:
        """Check if request is still eligible for fulfillment.

        Returns:
            Tuple of (is_eligible, list_of_issues).
        """
        ...


# ═══════════════════════════════════════════════════════════════════════
# Exceptions
# ═══════════════════════════════════════════════════════════════════════


class OptimizationError(Exception):
    """Base optimization error."""

    def __init__(self, message: str, code: str = "OPTIMIZATION_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message)


class InfeasibleProblemError(OptimizationError):
    """Raised when the optimization problem has no feasible solution."""

    def __init__(self, message: str = "No feasible allocation found", details: dict | None = None):
        super().__init__(message, "INFEASIBLE_PROBLEM", details)


class SolverTimeoutError(OptimizationError):
    """Raised when solver exceeds time limit."""

    def __init__(self, message: str = "Solver timed out", details: dict | None = None):
        super().__init__(message, "SOLVER_TIMEOUT", details)


class InvalidContextError(OptimizationError):
    """Raised when optimization context is invalid."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, "INVALID_CONTEXT", details)
