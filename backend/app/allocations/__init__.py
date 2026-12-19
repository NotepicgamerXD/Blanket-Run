"""Allocations module - approval, revalidation, idempotency and transactional reservation.

Human approval required before reservation.
Revalidates stock, request state, eligibility and permissions in transaction.
"""

from __future__ import annotations

from app.allocations.api import router as allocations_router
from app.allocations.models import (
    ALLOCATION_TRANSITIONS,
    Allocation,
    AllocationApproveRequest,
    AllocationCancelRequest,
    AllocationDTO,
    AllocationListDTO,
    AllocationListResponse,
    AllocationRejectRequest,
    AllocationStatus,
    AllocationStatusHistory,
    AllocationStatusHistoryDTO,
    is_valid_transition,
)
from app.allocations.service import (
    AllocationError,
    AllocationNotFoundError,
    AllocationService,
    CancellationError,
    FulfillmentError,
    IdempotencyConflictError,
    InvalidTransitionError,
    ProposalNotFoundError,
    ReservationError,
    RevalidationError,
)
from app.allocations.scheduler import (
    AllocationScheduler,
    get_scheduler,
    start_scheduler,
    stop_scheduler,
    scheduler_lifespan,
)

__all__ = [
    # Models
    "Allocation",
    "AllocationStatus",
    "AllocationStatusHistory",
    "is_valid_transition",
    "ALLOCATION_TRANSITIONS",
    # DTOs
    "AllocationDTO",
    "AllocationListDTO",
    "AllocationStatusHistoryDTO",
    "AllocationApproveRequest",
    "AllocationRejectRequest",
    "AllocationCancelRequest",
    "AllocationListResponse",
    # Service
    "AllocationService",
    "AllocationError",
    "AllocationNotFoundError",
    "InvalidTransitionError",
    "ProposalNotFoundError",
    "RevalidationError",
    "ReservationError",
    "FulfillmentError",
    "CancellationError",
    "IdempotencyConflictError",
    # Scheduler
    "AllocationScheduler",
    "get_scheduler",
    "start_scheduler",
    "stop_scheduler",
    "scheduler_lifespan",
    # Router
    "allocations_router",
]