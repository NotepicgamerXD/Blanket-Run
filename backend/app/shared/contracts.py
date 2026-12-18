"""Shared domain contracts - Type definitions only (Rudra owns implementations).

These are protocol interfaces and type aliases for cross-module consumption.
Actual SQLAlchemy models live in Rudra's app.shared.models package.
Do not create duplicate ORM models here.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Sequence
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

# ═══════════════════════════════════════════════════════════════════════
# Enums (Proposed - Require Rudra Confirmation)
# ═══════════════════════════════════════════════════════════════════════


class MembershipRole(StrEnum):
    """Organization membership roles."""

    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    VOLUNTEER = "volunteer"
    VIEWER = "viewer"


class InventoryBatchStatus(StrEnum):
    """Inventory batch lifecycle states."""

    AVAILABLE = "available"
    RESERVED = "reserved"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    EXPIRED = "expired"
    DAMAGED = "damaged"
    RECALLED = "recalled"


class MovementType(StrEnum):
    """Inventory movement types for audit trail."""

    RECEIVED = "received"
    RESERVED = "reserved"
    RESERVATION_RELEASED = "reservation_released"
    PICKUP = "pickup"
    DELIVERY = "delivery"
    PARTIAL_DELIVERY = "partial_delivery"
    RETURN = "return"
    ADJUSTMENT = "adjustment"
    EXPIRED = "expired"
    DAMAGED = "damaged"
    RECALLED = "recalled"


class RequestStatus(StrEnum):
    """Resource request lifecycle states."""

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
    """Request priority levels."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"
    EMERGENCY = "emergency"


# ═══════════════════════════════════════════════════════════════════════
# Protocol Interfaces (Read-only views for consumers)
# ═══════════════════════════════════════════════════════════════════════


class UserProtocol(Protocol):
    """Minimal user interface for authorization and audit."""

    id: UUID
    cognito_sub: str
    email: str
    full_name: str | None
    is_active: bool


class OrganizationProtocol(Protocol):
    """Minimal organization interface for scoping."""

    id: UUID
    name: str
    slug: str
    is_active: bool


class MembershipProtocol(Protocol):
    """Minimal membership interface for permission checks."""

    id: UUID
    user_id: UUID
    organization_id: UUID
    role: MembershipRole
    permissions: list[str]
    is_active: bool


class InventoryBatchProtocol(Protocol):
    """Minimal inventory batch interface for optimization snapshots."""

    id: UUID
    organization_id: UUID
    sku: str
    name: str
    category: str | None
    unit_of_measure: str
    quantity_total: int
    quantity_available: int
    quantity_reserved: int
    quantity_in_transit: int
    status: InventoryBatchStatus
    location: str | None
    expiration_date: date | None
    received_date: date
    metadata: dict[str, Any]


class InventoryMovementProtocol(Protocol):
    """Minimal inventory movement interface for audit."""

    id: UUID
    batch_id: UUID
    organization_id: UUID
    type: MovementType
    quantity: int
    quantity_before: int
    quantity_after: int
    reference_type: str | None
    reference_id: UUID | None
    actor_id: UUID
    notes: str | None
    created_at: datetime


class RequestProtocol(Protocol):
    """Minimal request interface for optimization."""

    id: UUID
    organization_id: UUID
    request_number: str
    title: str
    description: str | None
    status: RequestStatus
    priority: RequestPriority
    needed_by: date | None
    delivery_address: str | None
    delivery_instructions: str | None
    contact_name: str | None
    contact_phone: str | None
    contact_email: str | None
    metadata: dict[str, Any]
    created_by: UUID
    approved_by: UUID | None
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class RequestItemProtocol(Protocol):
    """Minimal request item interface for optimization."""

    id: UUID
    request_id: UUID
    sku: str
    name: str
    description: str | None
    category: str | None
    unit_of_measure: str
    quantity_requested: int
    quantity_fulfilled: int
    specifications: dict[str, Any]
    is_fulfilled: bool
    created_at: datetime
    updated_at: datetime


# ═══════════════════════════════════════════════════════════════════════
# Permission Constants (Proposed - Require Rudra Confirmation)
# ═══════════════════════════════════════════════════════════════════════


class Permissions:
    """Standardized permission strings."""

    # Inventory
    INVENTORY_READ = "inventory:read"
    INVENTORY_WRITE = "inventory:write"
    INVENTORY_DELETE = "inventory:delete"

    # Requests
    REQUESTS_READ = "requests:read"
    REQUESTS_WRITE = "requests:write"
    REQUESTS_DELETE = "requests:delete"

    # Allocations
    ALLOCATIONS_READ = "allocations:read"
    ALLOCATIONS_APPROVE = "allocations:approve"
    ALLOCATIONS_MANAGE = "allocations:manage"

    # Volunteers
    VOLUNTEERS_READ = "volunteers:read"
    VOLUNTEERS_ASSIGN = "volunteers:assign"
    VOLUNTEERS_MANAGE = "volunteers:manage"

    # Deliveries
    DELIVERIES_READ = "deliveries:read"
    DELIVERIES_MANAGE = "deliveries:manage"

    # Audit
    AUDIT_READ = "audit:read"

    # Analytics
    ANALYTICS_READ = "analytics:read"

    # Organization
    ORG_SETTINGS = "org:settings"
    ORG_MEMBERS = "org:members"


# ═══════════════════════════════════════════════════════════════════════
# Repository Interfaces (For dependency injection)
# ═══════════════════════════════════════════════════════════════════════


class OrganizationRepository(Protocol):
    """Repository interface for organization access."""

    @abstractmethod
    async def get_by_id(self, org_id: UUID) -> OrganizationProtocol | None: ...

    @abstractmethod
    async def get_by_slug(self, slug: str) -> OrganizationProtocol | None: ...


class MembershipRepository(Protocol):
    """Repository interface for membership/permission checks."""

    @abstractmethod
    async def get_by_user_and_org(
        self, user_id: UUID, org_id: UUID
    ) -> MembershipProtocol | None: ...

    @abstractmethod
    async def has_permission(self, user_id: UUID, org_id: UUID, permission: str) -> bool: ...

    @abstractmethod
    async def get_user_roles(self, user_id: UUID, org_id: UUID) -> list[MembershipRole]: ...


class InventoryBatchRepository(Protocol):
    """Repository interface for reading inventory snapshots."""

    @abstractmethod
    async def get_eligible_for_optimization(
        self,
        org_id: UUID,
        *,
        categories: Sequence[str] | None = None,
        location: str | None = None,
        exclude_expired: bool = True,
        min_quantity_available: int = 1,
    ) -> Sequence[InventoryBatchProtocol]:
        """Get inventory batches eligible for optimization."""
        ...

    @abstractmethod
    async def get_eligible_for_optimization_in_session(
        self,
        session,
        org_id: UUID,
        *,
        categories: Sequence[str] | None = None,
        location: str | None = None,
        exclude_expired: bool = True,
        min_quantity_available: int = 1,
    ) -> Sequence[InventoryBatchProtocol]:
        """Get inventory batches eligible for optimization using a specific session."""
        ...

    @abstractmethod
    async def get_by_ids(
        self, org_id: UUID, batch_ids: Sequence[UUID]
    ) -> Sequence[InventoryBatchProtocol]:
        """Get specific batches by IDs (for revalidation)."""
        ...

    @abstractmethod
    async def get_available_quantity(self, org_id: UUID, batch_id: UUID) -> int:
        """Get current available quantity for a batch."""
        ...


class RequestRepository(Protocol):
    """Repository interface for reading requests."""

    @abstractmethod
    async def get_outstanding_for_optimization(
        self,
        org_id: UUID,
        *,
        statuses: Sequence[RequestStatus] | None = None,
        priorities: Sequence[RequestPriority] | None = None,
        needed_by_before: date | None = None,
    ) -> Sequence[RequestProtocol]:
        """Get requests eligible for optimization matching."""
        ...

    @abstractmethod
    async def get_outstanding_for_optimization_in_session(
        self,
        session,
        org_id: UUID,
        *,
        statuses: Sequence[RequestStatus] | None = None,
        priorities: Sequence[RequestPriority] | None = None,
        needed_by_before: date | None = None,
    ) -> Sequence[RequestProtocol]:
        """Get requests eligible for optimization matching using a specific session."""
        ...

    @abstractmethod
    async def get_items_for_requests(
        self, request_ids: Sequence[UUID]
    ) -> Sequence[RequestItemProtocol]:
        """Get request items for a set of requests."""
        ...

    @abstractmethod
    async def get_items_for_requests_in_session(
        self, session, request_ids: Sequence[UUID]
    ) -> Sequence[RequestItemProtocol]:
        """Get request items for a set of requests using a specific session."""
        ...

    @abstractmethod
    async def get_by_id(self, org_id: UUID, request_id: UUID) -> RequestProtocol | None: ...


class InventoryMovementRepository(Protocol):
    """Repository interface for inventory audit trail."""

    @abstractmethod
    async def get_for_batch(
        self, batch_id: UUID, *, limit: int = 100
    ) -> Sequence[InventoryMovementProtocol]: ...

    @abstractmethod
    async def get_for_organization(
        self, org_id: UUID, *, limit: int = 1000
    ) -> Sequence[InventoryMovementProtocol]: ...


# ═══════════════════════════════════════════════════════════════════════
# Auth Dependencies (Rudra Provides - Protocol for Type Hints)
# ═══════════════════════════════════════════════════════════════════════


class AuthDependencies(Protocol):
    """Protocol for Rudra's auth dependencies."""

    async def get_current_user(self) -> UserProtocol:
        """Validate JWT and return current user."""
        ...

    async def get_current_organization(self) -> OrganizationProtocol:
        """Validate user has active membership and return organization."""
        ...

    def require_permission(self, permission: str) -> Any:
        """Dependency factory for permission checks."""
        ...


# Module-level instance for type hints (implemented by Rudra)
auth: AuthDependencies | None = None
