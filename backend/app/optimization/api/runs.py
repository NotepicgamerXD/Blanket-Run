"""Optimization runs API endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    DatabaseSession,
    IdempotencyKey,
    OrganizationID,
    Pagination,
)
from app.optimization.orchestration import get_optimization_orchestration_service
from app.optimization.schemas import (
    OptimizationRunRequest,
    OptimizationRunResponse,
)

router = APIRouter(prefix="/optimization", tags=["optimization"])


@router.post(
    "/runs",
    response_model=OptimizationRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Create and execute an optimization run synchronously",
    description="""
    Triggers a new optimization run for the authenticated organization.

    The run executes **synchronously** and returns 200 OK with the full result
    when the solver completes. Use GET /runs/{id} to retrieve the run details later.

    The response includes the run_id, solver status, and full result summary.
    """,
)
async def create_optimization_run(
    run_request: OptimizationRunRequest,
    session: AsyncSession = Depends(DatabaseSession),
    org_id: UUID = Depends(OrganizationID),
    idempotency_key: IdempotencyKey = None,
    orchestration: Any = Depends(get_optimization_orchestration_service),
) -> Any:
    """Create and execute an optimization run synchronously.

    Args:
        run_request: Optimization run configuration
        session: Database session
        org_id: Organization ID from auth context
        idempotency_key: Optional idempotency key for duplicate detection

    Returns:
        OptimizationRunResponse with run_id, status, and full result

    Raises:
        HTTPException: For validation errors, authorization failures, or conflicts
    """
    # Import here to avoid circular imports
    from uuid import UUID

    from app.optimization.orchestration import get_optimization_orchestration_service

    try:
        result = await get_optimization_orchestration_service(session).run_optimization(
            org_id=org_id,
            run_request=run_request,
            triggered_by=UUID("00000000-0000-0000-0000-000000000000"),  # TODO: Get from auth
        )

        return OptimizationRunResponse(
            run_id=UUID(result["run_id"]),
            organization_id=org_id,
            status=result["status"],
            result=result["result"],
            error=None,
            created_at=__import__("datetime").datetime.utcnow(),
        )

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/runs/{run_id}",
    summary="Get optimization run details",
    description="Retrieve details of an optimization run by ID.",
)
async def get_optimization_run(
    run_id: UUID,
    session: AsyncSession = Depends(DatabaseSession),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get optimization run details by ID.

    Args:
        run_id: Optimization run ID
        session: Database session
        org_id: Organization ID from auth context

    Returns:
        Optimization run details

    Raises:
        HTTPException: If run not found or not accessible
    """
    from app.optimization.repositories.optimization_run_repo import OptimizationRunRepositoryImpl

    repo = OptimizationRunRepositoryImpl(session)
    run = await repo.get_run(org_id, run_id)

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Optimization run not found",
        )

    return run


@router.get(
    "/runs/{run_id}/result",
    summary="Get optimization run result",
    description="Retrieve the full result of a completed optimization run including proposed allocations.",
)
async def get_optimization_result(
    run_id: UUID,
    session: AsyncSession = Depends(DatabaseSession),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """Get optimization run result with proposed allocations.

    Args:
        run_id: Optimization run ID
        session: Database session
        org_id: Organization ID from auth context

    Returns:
        Full optimization result with proposed allocations

    Raises:
        HTTPException: If run not found, not accessible, or not completed
    """
    from app.optimization.repositories.optimization_run_repo import (
        OptimizationRunRepositoryImpl,
        ProposedAllocationRepositoryImpl,
    )

    run_repo = OptimizationRunRepositoryImpl(session)
    proposal_repo = ProposedAllocationRepositoryImpl(session)

    run = await run_repo.get_run(org_id, run_id)
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Optimization run not found",
        )

    if run["status"] not in ("completed", "infeasible", "timeout", "model_invalid", "failed"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Run is not in a terminal state (current: {run['status']})",
        )

    proposals = await ProposedAllocationRepositoryImpl(session).get_proposals_for_run(UUID(run["id"]))

    return {
        "run_id": run["id"],
        "organization_id": run["organization_id"],
        "status": run["status"],
        "solver_status": run["solver_status"],
        "objective_value": run["objective_value"],
        "total_quantity_allocated": run.get("total_quantity_allocated", 0),
        "proposed_allocations": proposals,
        "completed_at": run["completed_at"],
    }


@router.get(
    "/runs",
    summary="List optimization runs",
    description="List optimization runs for the authenticated organization with pagination.",
)
async def list_optimization_runs(
    pagination: Pagination,
    session: AsyncSession = Depends(DatabaseSession),
    org_id: UUID = Depends(OrganizationID),
) -> Any:
    """List optimization runs for the organization.

    Args:
        session: Database session
        org_id: Organization ID from auth context
        pagination: Pagination parameters

    Returns:
        List of optimization runs
    """
    from app.optimization.repositories.optimization_run_repo import OptimizationRunRepositoryImpl

    repo = OptimizationRunRepositoryImpl(session)
    return await repo.list_runs(org_id, limit=pagination.limit, offset=pagination.offset)
