"""SQLAlchemy models for optimization persistence.

These models are owned by the optimization module and do not depend on
Rudra's shared domain models. They use UUID foreign keys for shared entities
but do not declare ORM relationships to avoid coupling.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum as PyEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.base import Base


class OptimizationRunStatus(PyEnum):
    """Optimization run lifecycle statuses."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    INFEASIBLE = "infeasible"
    TIMEOUT = "timeout"
    MODEL_INVALID = "model_invalid"
    FAILED = "failed"


class OptimizationRun(Base):
    """Optimization run record.

    Stores all metadata about an optimization run including configuration,
    solver status, and execution metrics.
    """

    __tablename__ = "optimization_runs"

    # Identity
    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    # Organization scoping (FK to Rudra's organizations table)
    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Actor who triggered the run (FK to Rudra's users table)
    triggered_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Run status
    status: Mapped[OptimizationRunStatus] = mapped_column(
        Enum(OptimizationRunStatus, native_enum=False),
        nullable=False,
        default=OptimizationRunStatus.PENDING,
        index=True,
    )

    # Solver status (from OR-Tools)
    solver_status: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )

    # Objective score
    objective_value: Mapped[float | None] = mapped_column(nullable=True)

    # Objective weights (stored as JSON for reproducibility)
    objective_weights: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    # Policy version for audit trail
    policy_version: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Solver configuration (JSON)
    solver_config: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    # Snapshot reference
    snapshot_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )

    # Solver execution duration (seconds)
    solver_time_seconds: Mapped[float | None] = mapped_column(nullable=True)

    # Total execution duration (wall clock, seconds)
    total_time_seconds: Mapped[float | None] = mapped_column(nullable=True)

    # Proposal expiry (for allocation TTL)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Input summary (counts, filters)
    input_summary: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    # Error/diagnostic information
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_details: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )

    # Timestamps (UTC)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    snapshot: Mapped[OptimizationSnapshot | None] = relationship(
        back_populates="run", uselist=False
    )
    proposed_allocations: Mapped[list[ProposedAllocation]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_optimization_runs_org_status", "organization_id", "status"),
        Index("ix_optimization_runs_org_created", "organization_id", "created_at"),
        Index("ix_optimization_runs_triggered_by", "triggered_by"),
    )


class OptimizationSnapshot(Base):
    """Immutable snapshot of optimization input data.

    Preserves the exact input used by a run for audit and debugging.
    """

    __tablename__ = "optimization_snapshots"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # Schema version for forward compatibility
    schema_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )

    # Snapshot timestamp
    snapshot_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # Inventory batch data (JSON array)
    inventory_batches: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )

    # Outstanding request data (JSON array)
    resource_requests: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )

    # Policy configuration used
    policy_config: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    # Input integrity hash (SHA256 of canonical JSON)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    # Relationships
    run: Mapped[OptimizationRun] = relationship(back_populates="snapshot")

    __table_args__ = (
        Index("ix_optimization_snapshots_run", "run_id"),
    )


class ProposedAllocationStatus(PyEnum):
    """Proposed allocation lifecycle statuses."""

    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


class ProposedAllocation(Base):
    """Proposed allocation from optimizer (pre-approval)."""

    __tablename__ = "proposed_allocations"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Shared domain entity references (FKs to Rudra's tables)
    batch_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("inventory_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    request_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    request_item_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("request_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Allocation details
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_of_measure: Mapped[str] = mapped_column(String(32), nullable=False)

    # Scoring
    priority_weight: Mapped[float] = mapped_column(default=1.0)
    fill_rate: Mapped[float] = mapped_column(nullable=False)

    # Proposal status
    status: Mapped[ProposedAllocationStatus] = mapped_column(
        Enum(ProposedAllocationStatus, native_enum=False),
        nullable=False,
        default=ProposedAllocationStatus.PROPOSED,
        index=True,
    )

    # Explanation and evidence
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    eligibility_evidence: Mapped[list[str] | None] = mapped_column(
        JSON, nullable=True
    )
    objective_contribution: Mapped[dict[str, float] | None] = mapped_column(
        JSON, nullable=True
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationships
    run: Mapped[OptimizationRun] = relationship(back_populates="proposed_allocations")

    __table_args__ = (
        Index("ix_proposed_allocations_run_status", "run_id", "status"),
        Index("ix_proposed_allocations_batch", "batch_id"),
        Index("ix_proposed_allocations_request", "request_id"),
    )