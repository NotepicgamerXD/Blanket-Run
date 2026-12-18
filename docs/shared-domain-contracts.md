# Shared Domain Contracts

**Owner**: Rudra (Auth/Platform team)
**Consumers**: Backend (Optimization, Allocations, Volunteers, Deliveries, Audit, Analytics), Frontend

This document defines the models, enums, and API contracts that require explicit agreement before implementation. **Do not create duplicate models.**

---

## Contract Status Legend

| Status | Meaning |
|--------|---------|
| ✅ **Confirmed** | Implemented by Rudra, stable, safe to consume |
| 🟡 **Proposed** | Designed by consumer, awaiting Rudra review/implementation |
| 🔴 **Pending** | Not yet designed, blocking implementation |

---

## 1. User Model

**Status**: 🔴 Pending (Rudra to implement)

```python
# app/shared/models/user.py (Rudra owns implementation)
class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    cognito_sub: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32))
    avatar_url: Mapped[str | None] = mapped_column(String(512))
    locale: Mapped[str] = mapped_column(String(10), default="en")
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column()

    # Relationships
    memberships: Mapped[list["Membership"]] = relationship(back_populates="user")
```

### Required Fields for Consumers
| Field | Type | Description | Status |
|-------|------|-------------|--------|
| `id` | UUID | Primary key | 🔴 Pending |
| `cognito_sub` | str | Cognito subject claim | 🔴 Pending |
| `email` | str | Unique email | 🔴 Pending |
| `full_name` | str? | Display name | 🔴 Pending |
| `is_active` | bool | Account status | 🔴 Pending |

### API Contract
```typescript
// GET /api/v1/auth/me
interface CurrentUserResponse {
  user: {
    id: string;           // UUID
    cognito_sub: string;
    email: string;
    full_name: string | null;
    phone: string | null;
    avatar_url: string | null;
    locale: string;
    timezone: string;
    is_active: boolean;
    created_at: string;   // ISO 8601
    updated_at: string;
    last_login_at: string | null;
  };
  memberships: MembershipSummary[];
}
```

---

## 2. Organization Model

**Status**: 🔴 Pending (Rudra to implement)

```python
# app/shared/models/organization.py (Rudra owns implementation)
class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(String(512))
    website: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))
    is_verified: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    settings: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    # Relationships
    memberships: Mapped[list["Membership"]] = relationship(back_populates="organization")
    inventory_batches: Mapped[list["InventoryBatch"]] = relationship(back_populates="organization")
    requests: Mapped[list["Request"]] = relationship(back_populates="organization")
```

### Required Fields for Consumers
| Field | Type | Description | Status |
|-------|------|-------------|--------|
| `id` | UUID | Primary key | 🔴 Pending |
| `name` | str | Display name | 🔴 Pending |
| `slug` | str | URL-safe identifier | 🔴 Pending |
| `is_active` | bool | Organization status | 🔴 Pending |

---

## 3. Membership Model (User ↔ Organization)

**Status**: 🔴 Pending (Rudra to implement)

```python
# app/shared/models/membership.py (Rudra owns implementation)
class MembershipRole(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    VOLUNTEER = "volunteer"
    VIEWER = "viewer"


class Membership(Base):
    __tablename__ = "memberships"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    role: Mapped[MembershipRole] = mapped_column(default=MembershipRole.VIEWER)
    permissions: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    joined_at: Mapped[datetime] = mapped_column(default=utcnow)
    invited_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    is_active: Mapped[bool] = mapped_column(default=True)

    # Relationships
    user: Mapped["User"] = relationship(back_populates="memberships")
    organization: Mapped["Organization"] = relationship(back_populates="memberships")

    __table_args__ = (
        UniqueConstraint("user_id", "organization_id", name="uq_user_org"),
    )
```

### Role Permissions Matrix

| Permission | Owner | Admin | Manager | Volunteer | Viewer |
|------------|-------|-------|---------|-----------|--------|
| Manage organization settings | ✅ | ✅ | ❌ | ❌ | ❌ |
| Manage members | ✅ | ✅ | ✅ | ❌ | ❌ |
| Create inventory batches | ✅ | ✅ | ✅ | ❌ | ❌ |
| Manage inventory | ✅ | ✅ | ✅ | ❌ | ❌ |
| Create requests | ✅ | ✅ | ✅ | ❌ | ❌ |
| Approve allocations | ✅ | ✅ | ✅ | ❌ | ❌ |
| Assign volunteers | ✅ | ✅ | ✅ | ❌ | ❌ |
| Manage deliveries | ✅ | ✅ | ✅ | ✅ | ❌ |
| View analytics | ✅ | ✅ | ✅ | ❌ | ✅ |
| View audit log | ✅ | ✅ | ✅ | ❌ | ✅ |

### API Contract
```typescript
// GET /api/v1/orgs/{org_id}/members
interface MembershipSummary {
  id: string;
  user_id: string;
  organization_id: string;
  role: "owner" | "admin" | "manager" | "volunteer" | "viewer";
  permissions: string[];
  joined_at: string;
  is_active: boolean;
  user: {
    id: string;
    email: string;
    full_name: string | null;
    avatar_url: string | null;
  };
}
```

---

## 4. Inventory Batch Model

**Status**: 🔴 Pending (Rudra to implement)

```python
# app/shared/models/inventory.py (Rudra owns implementation)
class InventoryBatchStatus(str, Enum):
    AVAILABLE = "available"
    RESERVED = "reserved"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    EXPIRED = "expired"
    DAMAGED = "damaged"
    RECALLED = "recalled"


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    sku: Mapped[str] = mapped_column(String(100), index=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(100))
    unit_of_measure: Mapped[str] = mapped_column(String(32), default="each")
    quantity_total: Mapped[int] = mapped_column(default=0)
    quantity_available: Mapped[int] = mapped_column(default=0)
    quantity_reserved: Mapped[int] = mapped_column(default=0)
    quantity_in_transit: Mapped[int] = mapped_column(default=0)
    status: Mapped[InventoryBatchStatus] = mapped_column(default=InventoryBatchStatus.AVAILABLE)
    location: Mapped[str | None] = mapped_column(String(255))
    expiration_date: Mapped[date | None] = mapped_column()
    received_date: Mapped[date] = mapped_column(default=date.today)
    donor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    metadata: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    # Relationships
    organization: Mapped["Organization"] = relationship(back_populates="inventory_batches")
    movements: Mapped[list["InventoryMovement"]] = relationship(back_populates="batch")
    reservations: Mapped[list["AllocationReservation"]] = relationship(back_populates="batch")
```

### Critical Invariants (Enforced by Allocations Module)
- `quantity_total = quantity_available + quantity_reserved + quantity_in_transit`
- `quantity_available >= 0` (never negative)
- Status transitions: `AVAILABLE → RESERVED → IN_TRANSIT → DELIVERED`
- Expired/damaged/recalled are terminal states

---

## 5. Inventory Movement Model (Audit Trail)

**Status**: 🔴 Pending (Rudra to implement)

```python
# app/shared/models/inventory_movement.py (Rudra owns implementation)
class MovementType(str, Enum):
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


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    batch_id: Mapped[UUID] = mapped_column(ForeignKey("inventory_batches.id"), index=True)
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    type: Mapped[MovementType]
    quantity: Mapped[int]  # Positive for in, negative for out
    quantity_before: Mapped[int]
    quantity_after: Mapped[int]
    reference_type: Mapped[str | None] = mapped_column(String(50))  # "allocation", "delivery", etc.
    reference_id: Mapped[UUID | None] = mapped_column()
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)

    # Relationships
    batch: Mapped["InventoryBatch"] = relationship(back_populates="movements")
    organization: Mapped["Organization"] = relationship()
    actor: Mapped["User"] = relationship()
```

---

## 6. Request Model

**Status**: 🔴 Pending (Rudra to implement)

```python
# app/shared/models/request.py (Rudra owns implementation)
class RequestStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    MATCHING = "matching"
    PROPOSAL_READY = "proposal_ready"
    APPROVED = "approved"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class RequestPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"
    EMERGENCY = "emergency"


class Request(Base):
    __tablename__ = "requests"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    request_number: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[RequestStatus] = mapped_column(default=RequestStatus.DRAFT, index=True)
    priority: Mapped[RequestPriority] = mapped_column(default=RequestPriority.NORMAL)
    needed_by: Mapped[date | None] = mapped_column(index=True)
    delivery_address: Mapped[str | None] = mapped_column(Text)
    delivery_instructions: Mapped[str | None] = mapped_column(Text)
    contact_name: Mapped[str | None] = mapped_column(String(255))
    contact_phone: Mapped[str | None] = mapped_column(String(32))
    contact_email: Mapped[str | None] = mapped_column(String(255))
    metadata: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    # Relationships
    organization: Mapped["Organization"] = relationship(back_populates="requests")
    items: Mapped[list["RequestItem"]] = relationship(back_populates="request", cascade="all, delete-orphan")
    allocations: Mapped[list["Allocation"]] = relationship(back_populates="request")
```

### Status Transitions
```
DRAFT → SUBMITTED → MATCHING → PROPOSAL_READY → APPROVED → PARTIALLY_FULFILLED → FULFILLED
                    ↓              ↓               ↓
                CANCELLED      CANCELLED      CANCELLED
                    ↓              ↓               ↓
                EXPIRED        EXPIRED         EXPIRED
```

---

## 7. Request Item Model

**Status**: 🔴 Pending (Rudra to implement)

```python
# app/shared/models/request_item.py (Rudra owns implementation)
class RequestItem(Base):
    __tablename__ = "request_items"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    request_id: Mapped[UUID] = mapped_column(ForeignKey("requests.id"), index=True)
    sku: Mapped[str] = mapped_column(String(100), index=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(100))
    unit_of_measure: Mapped[str] = mapped_column(String(32), default="each")
    quantity_requested: Mapped[int] = mapped_column(default=0)
    quantity_fulfilled: Mapped[int] = mapped_column(default=0)
    specifications: Mapped[dict] = mapped_column(JSONB, default=dict)  # size, color, etc.
    is_fulfilled: Mapped[bool] = mapped_column(default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    # Relationships
    request: Mapped["Request"] = relationship(back_populates="items")
    allocations: Mapped[list["AllocationItem"]] = relationship(back_populates="request_item")
```

### Critical Invariant
- `quantity_fulfilled <= quantity_requested`
- `is_fulfilled = (quantity_fulfilled >= quantity_requested)`

---

## 8. Authentication Dependencies (Rudra Provides)

**Status**: 🔴 Pending (Rudra to implement)

```python
# app/shared/auth.py (Rudra owns implementation)

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Validate JWT and return User model."""
    ...


async def get_current_organization(
    x_org_id: str = Header(alias="X-Organization-ID"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Organization:
    """Validate user has active membership in organization."""
    ...


def require_permission(permission: str):
    """Dependency factory for permission checks."""
    async def checker(
        user: User = Depends(get_current_user),
        org: Organization = Depends(get_current_organization),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        membership = await get_membership(db, user.id, org.id)
        if permission not in membership.permissions:
            raise ForbiddenError(f"Requires permission: {permission}")
    return Depends(checker)
```

### Header Requirements for All Your Endpoints
```
Authorization: Bearer <access_token>
X-Organization-ID: <org_uuid>
Idempotency-Key: <uuid>  # For mutating endpoints
```

---

## 9. Permission Strings (Standardized)

**Status**: 🟡 Proposed (Consumer designed, awaiting Rudra confirmation)

| Resource | Permissions |
|----------|-------------|
| `inventory` | `inventory:read`, `inventory:write`, `inventory:delete` |
| `requests` | `requests:read`, `requests:write`, `requests:delete` |
| `allocations` | `allocations:read`, `allocations:approve`, `allocations:manage` |
| `volunteers` | `volunteers:read`, `volunteers:assign`, `volunteers:manage` |
| `deliveries` | `deliveries:read`, `deliveries:manage` |
| `audit` | `audit:read` |
| `analytics` | `analytics:read` |
| `organization` | `org:settings`, `org:members` |

---

## 10. API Error Format (Shared)

**Status**: ✅ Confirmed (Implemented in Phase 0)

```typescript
interface APIError {
  code: string;
  message: string;
  details?: Record<string, unknown>;
  request_id?: string;
}
```

---

## 11. Optimization Integration Contracts (Consumer Owned)

**Status**: 🟡 Proposed (Implemented by consumer in Phase 1, for Rudra reference)

These are defined in `app.optimization.schemas` and `app.optimization.interfaces`.

### 11.1 InventoryBatchSnapshot (DTO for optimizer input)
```python
class InventoryBatchSnapshot(BaseModel):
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
    description: str | None

    def is_eligible_for_allocation(self) -> bool:
        return (status == AVAILABLE and quantity_available > 0
                and (expiration_date is None or expiration_date >= today()))
```

### 11.2 RequestItemSnapshot (DTO for optimizer input)
```python
class RequestItemSnapshot(BaseModel):
    id: UUID
    request_id: UUID
    sku: str
    name: str
    category: str | None
    unit_of_measure: str
    quantity_requested: int
    quantity_fulfilled: int
    specifications: dict[str, Any]
    is_fulfilled: bool

    @property
    def quantity_outstanding(self) -> int:
        return max(0, quantity_requested - quantity_fulfilled)

    def can_be_fulfilled(self) -> bool:
        return not is_fulfilled and quantity_outstanding > 0
```

### 11.3 ResourceRequestSnapshot (DTO for optimizer input)
```python
class ResourceRequestSnapshot(BaseModel):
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
    items: list[RequestItemSnapshot]

    @property
    def is_eligible_for_matching(self) -> bool:
        return status in {SUBMITTED, MATCHING, PROPOSAL_READY} and any(item.can_be_fulfilled() for item in items)
```

### 11.4 OptimizationContext (Complete solver input)
```python
class OptimizationContext(BaseModel):
    organization_id: UUID
    inventory_batches: list[InventoryBatchSnapshot]
    resource_requests: list[ResourceRequestSnapshot]
    time_limit_seconds: float = 30.0
    max_solutions: int = 10
    min_fill_rate: float = 0.0
    respect_priority: bool = True
    respect_expiration: bool = True
    respect_location: bool = False
```

### 11.5 ProposedAllocation (Solver output)
```python
class ProposedAllocation(BaseModel):
    batch_id: UUID
    request_id: UUID
    request_item_id: UUID
    quantity: int
    unit_of_measure: str
    priority_weight: float = 1.0
    fill_rate: float
    notes: str | None
```

### 11.6 OptimizationResult (Complete solver output)
```python
class OptimizationResult(BaseModel):
    run_id: UUID
    organization_id: UUID
    proposed_allocations: list[ProposedAllocation]
    total_requests_considered: int
    total_batches_considered: int
    requests_fully_fulfilled: int
    requests_partially_fulfilled: int
    requests_unfulfilled: int
    total_quantity_allocated: int
    solver_status: str
    solver_time_seconds: float
    objective_value: float | None
```

---

## 12. Repository Interfaces (Rudra Implements)

**Status**: 🟡 Proposed (Defined in `app.optimization.interfaces` and `app.shared.contracts`)

### 12.1 SnapshotBuilder (Converts ORM → DTO)
```python
class SnapshotBuilder(Protocol):
    async def build_inventory_snapshots(...) -> Sequence[InventoryBatchSnapshot]: ...
    async def build_request_snapshots(...) -> Sequence[ResourceRequestSnapshot]: ...
    async def build_optimization_context(...) -> OptimizationContext: ...
```

### 12.2 InventoryBatchRepository (Read-only for optimization)
```python
class InventoryBatchRepository(Protocol):
    async def get_eligible_for_optimization(...) -> Sequence[InventoryBatchProtocol]: ...
    async def get_by_ids(...) -> Sequence[InventoryBatchProtocol]: ...
    async def get_available_quantity(...) -> int: ...
```

### 12.3 RequestRepository (Read-only for optimization)
```python
class RequestRepository(Protocol):
    async def get_outstanding_for_optimization(...) -> Sequence[RequestProtocol]: ...
    async def get_items_for_requests(...) -> Sequence[RequestItemProtocol]: ...
    async def get_by_id(...) -> RequestProtocol | None: ...
```

### 12.4 RevalidationService (For approval flow)
```python
class RevalidationService(Protocol):
    async def revalidate_proposal(...) -> tuple[bool, list[str]]: ...
    async def revalidate_batch_availability(...) -> tuple[bool, int]: ...
    async def revalidate_request_eligibility(...) -> tuple[bool, list[str]]: ...
```

---

## 13. Inventory Accounting Semantics (Proposed - Requires Rudra Confirmation)

**Status**: 🟡 Proposed (Documented in `docs/inventory-accounting.md`)

### Quantity Definitions
| Term | Symbol | Definition |
|------|--------|------------|
| **Total** | `Q_total` | Total units ever received in this batch (immutable after receipt) |
| **On-Hand** | `Q_onhand` | Physical units currently in storage = `Q_available + Q_reserved` |
| **Available** | `Q_available` | Units free for new reservations = `Q_total - Q_reserved - Q_in_transit` |
| **Reserved** | `Q_reserved` | Units committed to approved allocations, awaiting pickup |
| **In-Transit** | `Q_in_transit` | Units picked up by volunteer, en route to delivery |
| **Delivered** | `Q_delivered` | Units confirmed delivered to recipient (cumulative) |

### Fundamental Invariant
```
Q_total = Q_available + Q_reserved + Q_in_transit
```

### State Transitions
```
AVAILABLE ──reserve──▶ RESERVED ──pickup──▶ IN_TRANSIT ──deliver──▶ DELIVERED
    │                     │                  │                    │
    │                     │                  │                    │
    │              release│              return│                    │
    │                     ▼                  ▼                    │
    │                AVAILABLE          RESERVED                  │
    │                                     │                       │
    └──────────────expire/damage/recall───┴───────────────────────┘
                            (terminal states)
```

### Key Rule: Delivery Does Not Subtract Total
> **Critical**: DELIVERY and PARTIAL_DELIVERY **do not subtract from Q_total**.
> They only move quantity from IN_TRANSIT. The batch total remains unchanged.
> Delivered quantity is tracked cumulatively in the request fulfillment, not the batch.

---

## Approval Checklist for Rudra

Before consumer modules can be fully implemented, confirm:

- [ ] `User` model defined with required fields
- [ ] `Organization` model defined with required fields
- [ ] `Membership` model with role enum and permissions
- [ ] `InventoryBatch` model with quantity fields and status enum
- [ ] `InventoryMovement` model for audit trail
- [ ] `Request` model with status transitions
- [ ] `RequestItem` model with fulfillment tracking
- [ ] Auth dependencies (`get_current_user`, `get_current_organization`)
- [ ] Permission strings documented and implemented
- [ ] API contracts documented in OpenAPI
- [ ] `docs/shared-domain-contracts.md` updated with ✅ Confirmed items
- [ ] Repository interfaces implemented in Rudra's data layer
- [ ] SnapshotBuilder implemented for optimization integration

---

## Consumer Implementation Notes

When implementing your modules:

1. **Import types only** from `app.shared.contracts` (Protocol interfaces)
2. **Use Rudra's auth dependencies** - don't create your own
3. **Reference shared models by UUID** in your tables (FKs to shared tables)
4. **Never modify shared tables** - only read or create movements
5. **Use organization_id from auth context** for all queries
6. **Validate permissions** using Rudra's `require_permission` dependency

Example:
```python
# app/optimization/service.py (Consumer code)
from app.shared.contracts import (
    InventoryBatchRepository,
    RequestRepository,
    SnapshotBuilder,
    Permissions,
)
from app.optimization.schemas import OptimizationContext, OptimizationResult
from app.optimization.interfaces import OptimizationService

class OptimizationServiceImpl:
    def __init__(
        self,
        snapshot_builder: SnapshotBuilder,
        inventory_repo: InventoryBatchRepository,
        request_repo: RequestRepository,
    ):
        self.snapshot_builder = snapshot_builder
        ...

    async def run_optimization(self, org_id: UUID, params: OptimizationRunRequest) -> OptimizationResult:
        context = await self.snapshot_builder.build_optimization_context(org_id, params)
        # Run OR-Tools CP-SAT solver on context
        ...
```