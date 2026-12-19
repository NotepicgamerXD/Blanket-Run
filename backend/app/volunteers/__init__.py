"""Volunteers module - eligibility and task assignment."""

from __future__ import annotations

from app.volunteers.models import (
    Volunteer,
    VolunteerStatus,
    VolunteerStatusHistory,
    is_valid_volunteer_transition,
    VolunteerDTO,
    VolunteerListDTO,
    VolunteerStatusHistoryDTO,
    VolunteerCreateRequest,
    VolunteerUpdateRequest,
    VolunteerActivateRequest,
    VolunteerDeactivateRequest,
    VolunteerSuspendRequest,
    VolunteerListResponse,
)
from app.volunteers.service import (
    VolunteerService,
    VolunteerError,
    VolunteerNotFoundError,
    InvalidVolunteerTransitionError,
    VolunteerEligibilityError,
    IdempotencyConflictError,
)

__all__ = [
    # Models
    "Volunteer",
    "VolunteerStatus",
    "VolunteerStatusHistory",
    "is_valid_volunteer_transition",
    # DTOs
    "VolunteerDTO",
    "VolunteerListDTO",
    "VolunteerStatusHistoryDTO",
    "VolunteerCreateRequest",
    "VolunteerUpdateRequest",
    "VolunteerActivateRequest",
    "VolunteerDeactivateRequest",
    "VolunteerSuspendRequest",
    "VolunteerListResponse",
    # Service
    "VolunteerService",
    "VolunteerError",
    "VolunteerNotFoundError",
    "InvalidVolunteerTransitionError",
    "VolunteerEligibilityError",
    "IdempotencyConflictError",
]