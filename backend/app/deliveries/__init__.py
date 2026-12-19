"""Deliveries module - pickup, transit, delivery, partial delivery, failure and discrepancy events.

Pickup changes reserved stock to in-transit.
Delivery must not subtract the same stock a second time.
"""

from __future__ import annotations

from app.deliveries.models import (
    DeliveryTask,
    DeliveryStatus,
    DeliveryStatusHistory,
    is_valid_delivery_transition,
    DELIVERY_TRANSITIONS,
    DeliveryTaskDTO,
    DeliveryTaskListDTO,
    DeliveryStatusHistoryDTO,
    DeliveryTaskCreateRequest,
    DeliveryAssignRequest,
    DeliveryAcceptRejectRequest,
    DeliveryPickupRequest,
    DeliveryConfirmRequest,
    DeliveryFailRequest,
    DeliveryDiscrepancyRequest,
    DeliveryReturnRequest,
    DeliveryReturnConfirmRequest,
    DeliveryReassignRequest,
    DeliveryCancelRequest,
    DeliveryListResponse,
)
from app.deliveries.service import (
    DeliveryService,
    DeliveryError,
    DeliveryTaskNotFoundError,
    InvalidDeliveryTransitionError,
    VolunteerNotEligibleError,
    QuantityExceedsError,
    AllocationNotReadyError,
    IdempotencyConflictError,
)

__all__ = [
    # Models
    "DeliveryTask",
    "DeliveryStatus",
    "DeliveryStatusHistory",
    "is_valid_delivery_transition",
    "DELIVERY_TRANSITIONS",
    # DTOs
    "DeliveryTaskDTO",
    "DeliveryTaskListDTO",
    "DeliveryStatusHistoryDTO",
    "DeliveryTaskCreateRequest",
    "DeliveryAssignRequest",
    "DeliveryAcceptRejectRequest",
    "DeliveryPickupRequest",
    "DeliveryConfirmRequest",
    "DeliveryFailRequest",
    "DeliveryDiscrepancyRequest",
    "DeliveryReturnRequest",
    "DeliveryReturnConfirmRequest",
    "DeliveryReassignRequest",
    "DeliveryCancelRequest",
    "DeliveryListResponse",
    # Service
    "DeliveryService",
    "DeliveryError",
    "DeliveryTaskNotFoundError",
    "InvalidDeliveryTransitionError",
    "VolunteerNotEligibleError",
    "QuantityExceedsError",
    "AllocationNotReadyError",
    "IdempotencyConflictError",
]