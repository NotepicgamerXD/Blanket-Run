"""Optimization run repository implementation."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.optimization.interfaces import (
    OptimizationRunRepository,
    ProposedAllocationRepository,
)
from app.optimization.persistence.models import (
    OptimizationRun,
    OptimizationRunStatus,
    OptimizationSnapshot,
    ProposedAllocation,
    ProposedAllocationStatus,
)


class OptimizationRunRepositoryImpl(OptimizationRunRepository):
    """SQLAlchemy implementation of OptimizationRunRepository."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_run(
        self,
        org_id: UUID,
        context: Any,  # OptimizationContext
        triggered_by: UUID,
    ) -> UUID:
        """Create a new optimization run record. Returns run_id."""

        # Create input summary
        input_summary = {
            "total_batches": len(context.inventory_batches),
            "total_requests": len(context.resource_requests),
            "eligible_batches": len(context.eligible_batches),
            "eligible_requests": len(context.eligible_requests),
            "time_limit_seconds": context.time_limit_seconds,
            "max_solutions": context.max_solutions,
            "filters": {
                "category_filter": getattr(context, "category_filter", None),
                "location_filter": getattr(context, "location_filter", None),
                "priority_filter": (
                    [p.value if hasattr(p, "value") else p for p in context.priority_filter]
                    if getattr(context, "priority_filter", None)
                    else None
                ),
                "needed_by_before": (
                    context.needed_by_before.isoformat()
                    if getattr(context, "needed_by_before", None)
                    else None
                ),
            },
        }

        # Create solver config snapshot
        solver_config = {
            "time_limit_seconds": context.time_limit_seconds,
            "max_solutions": context.max_solutions,
            "min_fill_rate": context.min_fill_rate,
            "respect_priority": context.respect_priority,
            "respect_expiration": context.respect_expiration,
            "respect_location": context.respect_location,
        }

        # Create objective weights snapshot
        objective_weights = {
            "priority_weight": 10.0 if context.respect_priority else 0.0,
            "urgency_weight": 5.0 if context.respect_priority else 0.0,
            "fairness_weight": 2.0,
            "expiry_weight": 3.0 if context.respect_expiration else 0.0,
            "proximity_weight": 1.0 if context.respect_location else 0.0,
            "fill_rate_weight": 8.0,
        }

        run = OptimizationRun(
            organization_id=context.organization_id,
            triggered_by=triggered_by,
            status=OptimizationRunStatus.PENDING,
            solver_config=solver_config,
            objective_weights=objective_weights,
            policy_version="1.0",
            input_summary=input_summary,
            solver_time_seconds=None,
            total_time_seconds=None,
            objective_value=None,
            solver_status=None,
            error_message=None,
            error_details=None,
        )

        self.session.add(run)
        await self.session.flush()

        # Create snapshot
        snapshot = await self._create_snapshot(run.id, context)

        run.snapshot_id = snapshot.id
        run.status = OptimizationRunStatus.PENDING

        await self.session.commit()
        return run.id

    async def _create_snapshot(self, run_id: UUID, context: Any) -> OptimizationSnapshot:
        """Create snapshot from optimization context."""
        import hashlib
        import json
        from datetime import datetime

        # Convert context to serializable dict
        inventory_data = []
        for batch in context.inventory_batches:
            inventory_data.append({
                "id": str(batch.id),
                "organization_id": str(batch.organization_id),
                "sku": batch.sku,
                "name": batch.name,
                "category": batch.category,
                "unit_of_measure": batch.unit_of_measure,
                "quantity_total": batch.quantity_total,
                "quantity_available": batch.quantity_available,
                "quantity_reserved": batch.quantity_reserved,
                "quantity_in_transit": batch.quantity_in_transit,
                "status": batch.status.value,
                "location": batch.location,
                "description": batch.description,
                "expiration_date": batch.expiration_date.isoformat() if batch.expiration_date else None,
                "received_date": batch.received_date.isoformat(),
                "metadata": batch.metadata,
            })

        request_data = []
        for request in context.resource_requests:
            items = []
            for item in request.items:
                items.append({
                    "id": str(item.id),
                    "request_id": str(item.request_id),
                    "sku": item.sku,
                    "name": item.name,
                    "category": item.category,
                    "unit_of_measure": item.unit_of_measure,
                    "quantity_requested": item.quantity_requested,
                    "quantity_fulfilled": item.quantity_fulfilled,
                    "specifications": item.specifications,
                    "is_fulfilled": item.is_fulfilled,
                })
            request_data.append({
                "id": str(request.id),
                "organization_id": str(request.organization_id),
                "request_number": request.request_number,
                "title": request.title,
                "description": request.description,
                "status": request.status.value,
                "priority": request.priority.value,
                "needed_by": request.needed_by.isoformat() if request.needed_by else None,
                "delivery_address": request.delivery_address,
                "delivery_instructions": request.delivery_instructions,
                "contact_name": request.contact_name,
                "contact_phone": request.contact_phone,
                "contact_email": request.contact_email,
                "metadata": request.metadata,
                "items": items,
            })

        policy_config = {
            "time_limit_seconds": context.time_limit_seconds,
            "max_solutions": context.max_solutions,
            "min_fill_rate": context.min_fill_rate,
            "respect_priority": context.respect_priority,
            "respect_expiration": context.respect_expiration,
            "respect_location": context.respect_location,
        }

        # Compute input hash for integrity
        canonical_input = json.dumps({
            "inventory_batches": inventory_data,
            "resource_requests": request_data,
            "policy_config": policy_config,
        }, sort_keys=True, default=str)
        input_hash = hashlib.sha256(canonical_input.encode()).hexdigest()

        snapshot = OptimizationSnapshot(
            run_id=run_id,
            schema_version=1,
            snapshot_at=datetime.utcnow(),
            inventory_batches=inventory_data,
            resource_requests=request_data,
            policy_config=policy_config,
            input_hash=input_hash,
        )

        self.session.add(snapshot)
        await self.session.flush()
        return snapshot

    async def update_run_result(
        self,
        run_id: UUID,
        result: Any,  # OptimizationResult
        status: str,
    ) -> None:
        """Update run with solver results."""
        run = await self.session.get(OptimizationRun, run_id)
        if not run:
            raise ValueError(f"Optimization run {run_id} not found")

        # Map string status to enum
        status_map = {
            "completed": "completed",
            "OPTIMAL": "completed",
            "FEASIBLE": "completed",
            "partial": "completed",
            "infeasible": "infeasible",
            "INFEASIBLE": "infeasible",
            "timeout": "timeout",
            "TIMEOUT": "timeout",
            "UNKNOWN": "timeout",
            "MODEL_INVALID": "model_invalid",
            "failed": "failed",
        }

        run.status = OptimizationRunStatus(mapped_status) if (mapped_status := status_map.get(status)) else OptimizationRunStatus.FAILED
        run.solver_status = result.solver_status
        run.objective_value = result.objective_value
        run.solver_time_seconds = result.solver_time_seconds
        run.completed_at = datetime.utcnow()
        run.total_time_seconds = result.solver_time_seconds  # Could be enhanced with wall time

        await self.session.commit()

    async def get_run(self, org_id: UUID, run_id: UUID) -> dict[str, Any] | None:
        """Get optimization run by ID."""
        stmt = select(OptimizationRun).where(
            OptimizationRun.id == run_id,
            OptimizationRun.organization_id == org_id,
        )
        result = await self.session.execute(stmt)
        run = result.scalar_one_or_none()

        if not run:
            return None

        return {
            "id": str(run.id),
            "organization_id": str(run.organization_id),
            "triggered_by": str(run.triggered_by) if run.triggered_by else None,
            "status": run.status.value,
            "solver_status": run.solver_status,
            "objective_value": run.objective_value,
            "objective_weights": run.objective_weights,
            "policy_version": run.policy_version,
            "solver_config": run.solver_config,
            "snapshot_id": str(run.snapshot_id) if run.snapshot_id else None,
            "solver_time_seconds": run.solver_time_seconds,
            "total_time_seconds": run.total_time_seconds,
            "input_summary": run.input_summary,
            "error_message": run.error_message,
            "error_details": run.error_details,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        }

    async def list_runs(
        self,
        org_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List optimization runs for organization."""
        stmt = (
            select(OptimizationRun)
            .where(OptimizationRun.organization_id == org_id)
            .order_by(OptimizationRun.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        runs = result.scalars().all()

        return [
            {
                "id": str(run.id),
                "organization_id": str(run.organization_id),
                "triggered_by": str(run.triggered_by) if run.triggered_by else None,
                "status": run.status.value,
                "solver_status": run.solver_status,
                "objective_value": run.objective_value,
                "created_at": run.created_at.isoformat() if run.created_at else None,
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            }
            for run in runs
        ]


class ProposedAllocationRepositoryImpl(ProposedAllocationRepository):
    """SQLAlchemy implementation of ProposedAllocationRepository."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_proposals(
        self,
        run_id: UUID,
        allocations: list[dict[str, Any]],
    ) -> list[UUID]:
        """Create proposed allocation records. Returns proposal IDs."""
        proposal_ids = []

        for alloc in allocations:
            proposal = ProposedAllocation(
                run_id=run_id,
                batch_id=UUID(alloc["batch_id"]),
                request_id=UUID(alloc["request_id"]),
                request_item_id=UUID(alloc["request_item_id"]),
                quantity=alloc["quantity"],
                unit_of_measure=alloc["unit_of_measure"],
                priority_weight=alloc.get("priority_weight", 1.0),
                fill_rate=alloc["fill_rate"],
                explanation=alloc.get("notes"),
                eligibility_evidence=alloc.get("eligibility_reasons"),
                objective_contribution=alloc.get("objective_contributions"),
                status=ProposedAllocationStatus.PROPOSED,
            )

            self.session.add(proposal)
            proposal_ids.append(proposal.id)

        await self.session.flush()
        return proposal_ids

    async def get_proposals_for_run(self, run_id: UUID) -> list[dict[str, Any]]:
        """Get all proposals for an optimization run."""
        stmt = select(ProposedAllocation).where(ProposedAllocation.run_id == run_id)
        result = await self.session.execute(stmt)
        proposals = result.scalars().all()

        return [
            {
                "id": str(p.id),
                "run_id": str(p.run_id),
                "batch_id": str(p.batch_id),
                "request_id": str(p.request_id),
                "request_item_id": str(p.request_item_id),
                "quantity": p.quantity,
                "unit_of_measure": p.unit_of_measure,
                "priority_weight": p.priority_weight,
                "fill_rate": p.fill_rate,
                "status": p.status.value,
                "explanation": p.explanation,
                "eligibility_evidence": p.eligibility_evidence,
                "objective_contribution": p.objective_contribution,
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "updated_at": p.updated_at.isoformat() if p.updated_at else None,
            }
            for p in proposals
        ]

    async def get_proposal(self, org_id: UUID, proposal_id: UUID) -> dict[str, Any] | None:
        """Get a specific proposal."""
        # Need to join with run to check org_id
        from app.optimization.persistence.models import OptimizationRun

        stmt = (
            select(ProposedAllocation)
            .join(OptimizationRun, ProposedAllocation.run_id == OptimizationRun.id)
            .where(
                ProposedAllocation.id == proposal_id,
                OptimizationRun.organization_id == org_id,
            )
        )
        result = await self.session.execute(stmt)
        proposal = result.scalar_one_or_none()

        if not proposal:
            return None

        return {
            "id": str(proposal.id),
            "run_id": str(proposal.run_id),
            "batch_id": str(proposal.batch_id),
            "request_id": str(proposal.request_id),
            "request_item_id": str(proposal.request_item_id),
            "quantity": proposal.quantity,
            "unit_of_measure": proposal.unit_of_measure,
            "priority_weight": proposal.priority_weight,
            "fill_rate": proposal.fill_rate,
            "status": proposal.status.value,
            "explanation": proposal.explanation,
            "eligibility_evidence": proposal.eligibility_evidence,
            "objective_contribution": proposal.objective_contribution,
            "created_at": proposal.created_at.isoformat() if proposal.created_at else None,
            "updated_at": proposal.updated_at.isoformat() if proposal.updated_at else None,
        }
