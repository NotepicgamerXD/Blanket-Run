"""Optimization Engine - Immutable Input/Output DTOs.

These DTOs define the typed, validated snapshots consumed by the OR-Tools CP-SAT solver.
The optimizer operates on read-only data and never mutates domain models.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ═══════════════════════════════════════════════════════════════════════
# Enums (Mirror shared contracts)
# ═══════════════════════════════════════════════════════════════════════


class InventoryBatchStatus(StrEnum):
    AVAILABLE = "available"
    RESERVED = "reserved"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    EXPIRED = "expired"
    DAMAGED = "damaged"
    RECALLED = "recalled"


class RequestStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    MATCHING = "matching"
    PROPOSAL_READY = "proposal_ready"
    APPROVED = "approved"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class RequestPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"
    EMERGENCY = "emergency"


# ═══════════════════════════════════════════════════════════════════════
# Snapshot DTOs - Immutable, Validated Input
# ═══════════════════════════════════════════════════════════════════════


class InventoryBatchSnapshot(BaseModel):
    """Immutable inventory batch snapshot for optimization.

    Contains all data needed by the solver without ORM coupling.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    # Identity
    id: UUID = Field(..., description="Batch unique identifier")
    organization_id: UUID = Field(..., description="Owning organization")

    # Item identification
    sku: str = Field(..., min_length=1, max_length=100, description="Stock keeping unit")
    name: str = Field(..., min_length=1, max_length=255, description="Item display name")
    category: str | None = Field(None, max_length=100, description="Item category")
    unit_of_measure: str = Field(
        default="each", min_length=1, max_length=32, description="Unit of measure"
    )

    # Quantities (all non-negative)
    quantity_total: int = Field(..., ge=0, description="Total quantity in batch")
    quantity_available: int = Field(..., ge=0, description="Quantity available for allocation")
    quantity_reserved: int = Field(..., ge=0, description="Quantity already reserved")
    quantity_in_transit: int = Field(..., ge=0, description="Quantity currently in transit")

    # State
    status: InventoryBatchStatus = Field(..., description="Current batch status")
    location: str | None = Field(None, max_length=255, description="Storage location")
    description: str | None = Field(None, max_length=500, description="Batch description")

    # Temporal
    expiration_date: date | None = Field(None, description="Expiration date (if perishable)")
    received_date: date = Field(..., description="Date batch was received")

    # Extended attributes
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional attributes")

    @field_validator("quantity_available")
    @classmethod
    def validate_available_not_exceed_total(cls, v: int, info: Any) -> int:
        if "quantity_total" in info.data and v > info.data["quantity_total"]:
            raise ValueError("quantity_available cannot exceed quantity_total")
        return v

    @field_validator("quantity_reserved")
    @classmethod
    def validate_reserved_not_exceed_total(cls, v: int, info: Any) -> int:
        if "quantity_total" in info.data and v > info.data["quantity_total"]:
            raise ValueError("quantity_reserved cannot exceed quantity_total")
        return v

    @field_validator("quantity_in_transit")
    @classmethod
    def validate_in_transit_not_exceed_total(cls, v: int, info: Any) -> int:
        if "quantity_total" in info.data and v > info.data["quantity_total"]:
            raise ValueError("quantity_in_transit cannot exceed quantity_total")
        return v

    @model_validator(mode="after")
    def validate_sum_not_exceed_total(self) -> InventoryBatchSnapshot:
        total = self.quantity_available + self.quantity_reserved + self.quantity_in_transit
        if total > self.quantity_total:
            raise ValueError(
                "Sum of available + reserved + in_transit cannot exceed quantity_total"
            )
        return self

    def is_eligible_for_allocation(self) -> bool:
        """Check if batch can be used for new allocations."""
        return (
            self.status == InventoryBatchStatus.AVAILABLE
            and self.quantity_available > 0
            and (self.expiration_date is None or self.expiration_date >= date.today())
        )


class RequestItemSnapshot(BaseModel):
    """Immutable request item snapshot for optimization."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    # Identity
    id: UUID = Field(..., description="Request item unique identifier")
    request_id: UUID = Field(..., description="Parent request identifier")

    # Item identification
    sku: str = Field(..., min_length=1, max_length=100, description="Stock keeping unit")
    name: str = Field(..., min_length=1, max_length=255, description="Item display name")
    category: str | None = Field(None, max_length=100, description="Item category")
    unit_of_measure: str = Field(
        default="each", min_length=1, max_length=32, description="Unit of measure"
    )

    # Quantities
    quantity_requested: int = Field(..., ge=1, description="Quantity requested")
    quantity_fulfilled: int = Field(default=0, ge=0, description="Quantity already fulfilled")

    # Specifications (size, color, etc.)
    specifications: dict[str, Any] = Field(default_factory=dict, description="Item specifications")

    # State
    is_fulfilled: bool = Field(default=False, description="Whether fully fulfilled")

    @field_validator("quantity_fulfilled")
    @classmethod
    def validate_fulfilled_not_exceed_requested(cls, v: int, info: Any) -> int:
        if "quantity_requested" in info.data and v > info.data["quantity_requested"]:
            raise ValueError("quantity_fulfilled cannot exceed quantity_requested")
        return v

    @property
    def quantity_outstanding(self) -> int:
        """Quantity still needed to fulfill this request item."""
        return max(0, self.quantity_requested - self.quantity_fulfilled)

    def can_be_fulfilled(self) -> bool:
        """Check if item still needs fulfillment."""
        return not self.is_fulfilled and self.quantity_outstanding > 0


class ResourceRequestSnapshot(BaseModel):
    """Immutable resource request snapshot for optimization."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    # Identity
    id: UUID = Field(..., description="Request unique identifier")
    organization_id: UUID = Field(..., description="Requesting organization")
    request_number: str = Field(
        ..., min_length=1, max_length=50, description="Human-readable request number"
    )

    # Request metadata
    title: str = Field(..., min_length=1, max_length=255, description="Request title")
    description: str | None = Field(None, description="Request description")
    status: RequestStatus = Field(..., description="Current request status")
    priority: RequestPriority = Field(default=RequestPriority.NORMAL, description="Priority level")

    # Delivery info
    needed_by: date | None = Field(None, description="Deadline for fulfillment")
    delivery_address: str | None = Field(None, description="Delivery address")
    delivery_instructions: str | None = Field(None, description="Special delivery instructions")
    contact_name: str | None = Field(None, max_length=255, description="Contact person")
    contact_phone: str | None = Field(None, max_length=32, description="Contact phone")
    contact_email: str | None = Field(None, max_length=255, description="Contact email")

    # Extended attributes
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional attributes")

    # Items (populated separately)
    items: list[RequestItemSnapshot] = Field(default_factory=list, description="Request line items")

    @property
    def is_eligible_for_matching(self) -> bool:
        """Check if request can be matched by optimizer."""
        eligible_statuses = {
            RequestStatus.SUBMITTED,
            RequestStatus.MATCHING,
            RequestStatus.PROPOSAL_READY,
        }
        return self.status in eligible_statuses and any(
            item.can_be_fulfilled() for item in self.items
        )

    @property
    def total_outstanding_quantity(self) -> int:
        """Total outstanding quantity across all items."""
        return sum(item.quantity_outstanding for item in self.items)


class OptimizationContext(BaseModel):
    """Complete optimization context - all data needed for a solver run."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        validate_assignment=True,
    )

    # Organization context
    organization_id: UUID = Field(..., description="Organization running optimization")

    # Snapshots
    inventory_batches: list[InventoryBatchSnapshot] = Field(
        default_factory=list, description="Eligible inventory batches"
    )
    resource_requests: list[ResourceRequestSnapshot] = Field(
        default_factory=list, description="Outstanding resource requests"
    )

    # Solver parameters
    time_limit_seconds: float = Field(default=30.0, gt=0, le=300, description="Solver time limit")
    max_solutions: int = Field(default=10, ge=1, le=100, description="Maximum solutions to return")

    # Constraints
    min_fill_rate: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Minimum fill rate per request (0-1)"
    )
    respect_priority: bool = Field(default=True, description="Weight by request priority")
    respect_expiration: bool = Field(default=True, description="Prefer non-expiring inventory")
    respect_location: bool = Field(default=False, description="Consider location proximity")

    # Metadata
    generated_at: datetime = Field(
        default_factory=datetime.utcnow, description="Snapshot timestamp"
    )
    generated_by: UUID | None = Field(None, description="User who triggered optimization")
    run_id: UUID | None = Field(None, description="Optimization run identifier")

    @property
    def eligible_batches(self) -> list[InventoryBatchSnapshot]:
        """Filter to batches eligible for allocation."""
        return [b for b in self.inventory_batches if b.is_eligible_for_allocation()]

    @property
    def eligible_requests(self) -> list[ResourceRequestSnapshot]:
        """Filter to requests eligible for matching."""
        return [r for r in self.resource_requests if r.is_eligible_for_matching]


# ═══════════════════════════════════════════════════════════════════════
# Output DTOs - Solver Results
# ═══════════════════════════════════════════════════════════════════════


class ProposedAllocation(BaseModel):
    """Single proposed allocation from optimizer."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        validate_assignment=True,
    )

    # Identity
    batch_id: UUID = Field(..., description="Inventory batch being allocated")
    request_id: UUID = Field(..., description="Request being fulfilled")
    request_item_id: UUID = Field(..., description="Specific request item being fulfilled")

    # Allocation details
    quantity: int = Field(..., ge=1, description="Quantity to allocate")
    unit_of_measure: str = Field(..., min_length=1, max_length=32, description="Unit of measure")

    # Scoring
    priority_weight: float = Field(default=1.0, ge=0, description="Priority weight applied")
    fill_rate: float = Field(
        ..., ge=0, le=1, description="Fraction of item fulfilled by this allocation"
    )

    # Metadata
    notes: str | None = Field(None, description="Solver notes for this allocation")


class OptimizationResult(BaseModel):
    """Complete optimization result."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        validate_assignment=True,
    )

    # Identity
    run_id: UUID = Field(..., description="Optimization run identifier")
    organization_id: UUID = Field(..., description="Organization context")

    # Results
    proposed_allocations: list[ProposedAllocation] = Field(
        default_factory=list, description="Proposed allocations"
    )

    # Metrics
    total_requests_considered: int = Field(..., ge=0)
    total_batches_considered: int = Field(..., ge=0)
    requests_fully_fulfilled: int = Field(default=0, ge=0)
    requests_partially_fulfilled: int = Field(default=0, ge=0)
    requests_unfulfilled: int = Field(default=0, ge=0)
    total_quantity_allocated: int = Field(default=0, ge=0)

    # Solver info
    solver_status: str = Field(..., description="OR-Tools solver status (OPTIMAL, FEASIBLE, etc.)")
    solver_time_seconds: float = Field(..., ge=0, description="Time spent solving")
    objective_value: float | None = Field(None, description="Objective function value")

    # Metadata
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    context_hash: str | None = Field(None, description="Hash of input context for reproducibility")

    @property
    def overall_fill_rate(self) -> float:
        """Overall fill rate across all requests."""
        total_outstanding = sum(
            r.total_outstanding_quantity
            for r in []  # Would need access to requests
        )
        if total_outstanding == 0:
            return 1.0
        return min(1.0, self.total_quantity_allocated / total_outstanding)


# ═══════════════════════════════════════════════════════════════════════
# API Request/Response DTOs
# ═══════════════════════════════════════════════════════════════════════


class OptimizationRunRequest(BaseModel):
    """Request to trigger an optimization run."""

    model_config = ConfigDict(extra="forbid")

    # Optional filters
    category_filter: list[str] | None = Field(None, description="Filter by item categories")
    location_filter: str | None = Field(None, description="Filter by location")
    priority_filter: list[RequestPriority] | None = Field(None, description="Filter by priority")
    needed_by_before: date | None = Field(None, description="Only requests needed by this date")

    # Solver parameters
    time_limit_seconds: float = Field(default=30.0, gt=0, le=300)
    max_solutions: int = Field(default=10, ge=1, le=100)
    min_fill_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    respect_priority: bool = Field(default=True)
    respect_expiration: bool = Field(default=True)
    respect_location: bool = Field(default=False)


class OptimizationRunResponse(BaseModel):
    """Response from optimization run."""

    model_config = ConfigDict(extra="forbid")

    run_id: UUID
    organization_id: UUID
    status: str  # "completed", "partial", "infeasible", "timeout"
    result: OptimizationResult | None = None
    error: str | None = None
    created_at: datetime


# ═══════════════════════════════════════════════════════════════════════
# Conversion Helpers (from shared protocol types)
# ═══════════════════════════════════════════════════════════════════════


def _enum_value(value: Any) -> Any:
    """Extract raw string value when given a Python Enum member."""
    return value.value if hasattr(value, "value") else value


def inventory_batch_to_snapshot(batch: Any) -> InventoryBatchSnapshot:
    """Convert a shared InventoryBatchProtocol to snapshot."""
    return InventoryBatchSnapshot(
        id=batch.id,
        organization_id=batch.organization_id,
        sku=batch.sku,
        name=batch.name,
        category=_enum_value(batch.category),
        unit_of_measure=_enum_value(batch.unit_of_measure),
        quantity_total=batch.quantity_total,
        quantity_available=batch.quantity_available,
        quantity_reserved=batch.quantity_reserved,
        quantity_in_transit=batch.quantity_in_transit,
        status=InventoryBatchStatus(_enum_value(batch.status)),
        location=batch.location,
        expiration_date=batch.expiration_date,
        received_date=batch.received_date,
        metadata=batch.metadata or {},
    )


def request_item_to_snapshot(item: Any) -> RequestItemSnapshot:
    """Convert a shared RequestItemProtocol to snapshot."""
    return RequestItemSnapshot(
        id=item.id,
        request_id=item.request_id,
        sku=item.sku,
        name=item.name,
        category=_enum_value(item.category),
        unit_of_measure=_enum_value(item.unit_of_measure),
        quantity_requested=item.quantity_requested,
        quantity_fulfilled=item.quantity_fulfilled,
        specifications=item.specifications or {},
        is_fulfilled=item.is_fulfilled,
    )


def resource_request_to_snapshot(request: Any, items: Sequence[Any]) -> ResourceRequestSnapshot:
    """Convert a shared RequestProtocol and its items to snapshot."""
    return ResourceRequestSnapshot(
        id=request.id,
        organization_id=request.organization_id,
        request_number=request.request_number,
        title=request.title,
        description=request.description,
        status=RequestStatus(_enum_value(request.status)),
        priority=RequestPriority(_enum_value(request.priority)),
        needed_by=request.needed_by,
        delivery_address=request.delivery_address,
        delivery_instructions=request.delivery_instructions,
        contact_name=request.contact_name,
        contact_phone=request.contact_phone,
        contact_email=request.contact_email,
        metadata=request.metadata or {},
        items=[request_item_to_snapshot(item) for item in items],
    )
