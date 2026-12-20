"""Optimization orchestration service.

This service coordinates the full optimization workflow:
1. Validates the requesting actor and organization
2. Captures the input snapshot (in REPEATABLE READ transaction)
3. Validates the snapshot
4. Creates an optimization run record
5. Executes the CP-SAT solver (outside DB transaction)
10. Persists solver status and diagnostics
11. Persists proposed allocations
12. Marks the run as completed, infeasible, failed or timed out
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.optimization.interfaces import (
    InfeasibleProblemError,
    InvalidContextError,
    OptimizationError,
    OptimizationService,
    SolverTimeoutError,
)
from app.optimization.persistence.models import OptimizationRunStatus
from app.optimization.repositories.optimization_run_repo import (
    OptimizationRunRepositoryImpl,
    ProposedAllocationRepositoryImpl,
)
from app.optimization.repositories.snapshot_builder import SnapshotBuilder, SyntheticSnapshotBuilder
from app.optimization.schemas import (
    OptimizationRunRequest,
)
from app.optimization.service import OptimizationServiceImpl


class OptimizationOrchestrationService:
    """Orchestration service for optimization runs."""

    def __init__(
        self,
        session: AsyncSession,
        snapshot_builder: SnapshotBuilder | None = None,
        solver_service: OptimizationService | None = None,
    ):
        """Initialize the orchestration service.

        Args:
            session: Database session
            snapshot_builder: Snapshot builder (uses synthetic if not provided)
            solver_service: Solver service (uses default if not provided)
        """
        self.session = session
        self.run_repo = OptimizationRunRepositoryImpl(session)
        self.proposal_repo = ProposedAllocationRepositoryImpl(session)
        self.snapshot_builder = snapshot_builder or SyntheticSnapshotBuilder()
        self.solver_service = solver_service or OptimizationServiceImpl()

    async def run_optimization(
        self,
        org_id: UUID,
        run_request: OptimizationRunRequest,
        triggered_by: UUID,
    ) -> dict[str, Any]:
        """Execute a full optimization run synchronously.

        Args:
            org_id: Organization ID (validated by caller)
            run_request: Optimization run request parameters
            triggered_by: User ID who triggered the run

        Returns:
            Dictionary with run_id and result summary

        Raises:
            InvalidContextError: If context validation fails
            InfeasibleProblemError: If no feasible solution exists
            SolverTimeoutError: If solver times out
            OptimizationError: For other failures

        HTTP Semantics:
            This method executes synchronously and returns 200 OK with the full result.
            The caller (API endpoint) should return 200 OK on success.
            Use GET /runs/{id} to retrieve the run details later.
        """
        orchestration_start = time.perf_counter()
        snapshot_build_start = None
        solver_start = None
        persistence_start = None

        # 1. Build optimization context from repositories (in REPEATABLE READ transaction)
        snapshot_build_start = time.perf_counter()
        context = await self.snapshot_builder.build_optimization_context(
            org_id, run_request
        )
        snapshot_build_duration = time.perf_counter() - snapshot_build_start

        # 2. Validate the context
        warnings = await self.solver_service.validate_context(context)
        if warnings:
            # Log warnings but don't fail
            pass

        # 3. Create optimization run record (in its own transaction)
        run_id = await self.run_repo.create_run(org_id, context, triggered_by)
        context = context.model_copy(update={"run_id": run_id, "generated_by": triggered_by})

        # Update status to RUNNING
        run = await self._get_run_for_update(run_id)
        run.status = OptimizationRunStatus.RUNNING
        run.started_at = datetime.utcnow()
        await self.session.commit()

        try:
            # 4. Execute the solver (outside DB transaction)
            solver_start = time.perf_counter()
            result = await self.solver_service.run_optimization(context)
            solver_duration = time.perf_counter() - solver_start

            # 6. Persist proposed allocations and update run (in its own transaction)
            persistence_start = time.perf_counter()

            allocation_dicts = [
                {
                    "batch_id": str(a.batch_id),
                    "request_id": str(a.request_id),
                    "request_item_id": str(a.request_item_id),
                    "quantity": a.quantity,
                    "unit_of_measure": a.unit_of_measure,
                    "priority_weight": a.priority_weight,
                    "fill_rate": a.fill_rate,
                    "notes": a.notes,
                    "eligibility_reasons": [a.notes] if a.notes else [],
                    "objective_contributions": {"priority": a.priority_weight, "fill_rate": a.fill_rate},
                }
                for a in result.proposed_allocations
            ]

            if allocation_dicts:
                await self.proposal_repo.create_proposals(run_id, allocation_dicts)

            # Update run with results
            await self.run_repo.update_run_result(run_id, result, result.solver_status)
            persistence_duration = time.perf_counter() - persistence_start

            # Calculate total time
            total_duration = time.perf_counter() - orchestration_start

            return {
                "run_id": str(run_id),
                "status": "completed" if result.solver_status in ("OPTIMAL", "FEASIBLE") else result.solver_status.lower(),
                "result": result,
                "timings": {
                    "requests_fully_fulfilled": result.requests_fully_fulfilled,
                    "requests_partially_fulfilled": result.requests_partially_fulfilled,
                    "requests_unfulfilled": result.requests_unfulfilled,
                    "total_quantity_allocated": result.total_quantity_allocated,
                    "objective_value": result.objective_value,
                    "solver_time_seconds": result.solver_time_seconds,
                    "total_time_seconds": total_duration,
                    "snapshot_build_seconds": snapshot_build_duration,
                    "solver_execution_seconds": solver_duration,
                    "persistence_seconds": persistence_duration,
                },
            }

        except InfeasibleProblemError as e:
            # Handle infeasible problem
            await self._mark_run_failed(
                run_id, "infeasible", str(e), e.details, time.perf_counter() - orchestration_start
            )
            raise

        except SolverTimeoutError as e:
            # Handle timeout
            await self._mark_run_failed(
                run_id, "timeout", str(e), e.details, time.perf_counter() - orchestration_start
            )
            raise

        except InvalidContextError as e:
            # Handle invalid context
            await self._mark_run_failed(
                run_id, "model_invalid", str(e), e.details, time.perf_counter() - orchestration_start
            )
            raise

        except Exception as e:
            # Handle unexpected errors
            await self._mark_run_failed(
                run_id, "failed", str(e), {"exception_type": type(e).__name__}, time.perf_counter() - orchestration_start
            )
            raise OptimizationError(f"Optimization failed: {e}") from e

    async def _get_run_for_update(self, run_id: UUID):
        """Get run for update within transaction."""
        from sqlalchemy import select

        from app.optimization.persistence.models import OptimizationRun

        stmt = select(OptimizationRun).where(
            OptimizationRun.id == (run_id if isinstance(run_id, UUID) else UUID(run_id))
        )
        result = await self.session.execute(stmt)
        run = result.scalar_one_or_none()
        if not run:
            raise ValueError(f"Run {run_id} not found")
        return run

    async def _mark_run_failed(
        self,
        run_id: UUID,
        status: str,
        error_message: str,
        error_details: dict | None,
        total_time: float,
    ) -> None:
        """Mark run as failed with error details."""

        run = await self._get_run_for_update(run_id)

        status_map = {
            "infeasible": OptimizationRunStatus.INFEASIBLE,
            "timeout": OptimizationRunStatus.TIMEOUT,
            "model_invalid": OptimizationRunStatus.MODEL_INVALID,
            "failed": OptimizationRunStatus.FAILED,
        }

        run.status = status_map.get(status, OptimizationRunStatus.FAILED)
        run.error_message = error_message
        run.error_details = error_details
        run.completed_at = datetime.utcnow()
        run.total_time_seconds = total_time

        await self.session.commit()


async def get_optimization_orchestration_service(
    session: AsyncSession = Depends(get_db),
) -> OptimizationOrchestrationService:
    """Factory function for dependency injection."""
    from app.inventory.service import InventoryService
    from app.optimization.repositories.snapshot_builder import SnapshotBuilderImpl
    from app.requests.service import RequestService

    return OptimizationOrchestrationService(
        session=session,
        snapshot_builder=SnapshotBuilderImpl(
            inventory_repo=InventoryService(session),
            request_repo=RequestService(session),
        ),
    )
