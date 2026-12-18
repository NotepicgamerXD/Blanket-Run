# Module Ownership

This document defines clear ownership boundaries for the Blanket Run backend modules.

## Team Members

| Role | Name | GitHub | Slack |
|------|------|--------|-------|
| Backend/Infra Lead | You | - | - |
| Auth/Platform Lead | Rudra | - | - |
| Frontend Lead | Abhinav | - | - |

## Ownership Matrix

| Module | Owner | Description | Key Files |
|--------|-------|-------------|-----------|
| **Authentication** | Rudra | Cognito integration, tokens, login flows | `app/shared/auth.py`, Cognito config |
| **Organizations** | Rudra | Org CRUD, membership, roles | `app/shared/models/org.py` |
| **Users** | Rudra | User profiles, preferences | `app/shared/models/user.py` |
| **Shared Platform APIs** | Rudra | Cross-cutting platform endpoints | `app/api/v1/platform.py` |
| **Dashboard/Frontend** | Abhinav | React app, UI components, state | `frontend/src/` |
| **AI Chat UI** | Abhinav | Chat interface, streaming responses | `frontend/src/components/Chat*` |
| **Optimization** | You | OR-Tools CP-SAT, proposals | `app/optimization/` |
| **Allocations** | You | Approval, reservation, inventory | `app/allocations/` |
| **Volunteers** | You | Eligibility, task assignment | `app/volunteers/` |
| **Deliveries** | You | Pickup, transit, delivery | `app/deliveries/` |
| **Audit** | You | Event logging, tamper-evident | `app/audit/` |
| **Analytics** | You | Read models, reporting | `app/analytics/` |
| **Storage Adapters** | You | S3/local abstraction | `app/storage/` |
| **AWS Infrastructure** | You | CDK/Terraform, deployment | `infrastructure/` |

## Shared Contracts (Require Agreement)

These models/contracts are **owned by Rudra** but **used by you**. Do not duplicate.

| Contract | Owner | Consumers | Status |
|----------|-------|-----------|--------|
| `User` model | Rudra | All | 🔴 Pending |
| `Organization` model | Rudra | All | 🔴 Pending |
| `Membership` model | Rudra | All | 🔴 Pending |
| `Role` enum | Rudra | All | 🔴 Pending |
| `Permission` system | Rudra | All | 🔴 Pending |
| `InventoryBatch` model | Rudra | You, Abhinav | 🔴 Pending |
| `InventoryMovement` model | Rudra | You | 🔴 Pending |
| `Request` model | Rudra | You, Abhinav | 🔴 Pending |
| `RequestItem` model | Rudra | You, Abhinav | 🔴 Pending |
| Auth dependency (`get_current_user`) | Rudra | You | 🔴 Pending |
| Org context dependency (`get_current_org`) | Rudra | You | 🔴 Pending |

## API Contract Boundaries

### Rudra Provides (You Consume)

```
GET    /api/v1/auth/me                    → Current user + memberships
GET    /api/v1/orgs/{org_id}              → Organization details
GET    /api/v1/orgs/{org_id}/members      → Org members with roles
POST   /api/v1/auth/token/refresh         → Refresh access token
```

### You Provide (Rudra/Abhinav Consume)

```
POST   /api/v1/optimization/proposals     → Generate allocation proposals
GET    /api/v1/optimization/proposals/{id}→ Get proposal details
POST   /api/v1/allocations/approve        → Approve proposal → reservation
GET    /api/v1/allocations/{id}           → Allocation status
POST   /api/v1/volunteers/tasks           → Assign volunteer task
GET    /api/v1/deliveries/{id}/track      → Delivery tracking
GET    /api/v1/audit/events               → Audit log (org-scoped)
GET    /api/v1/analytics/summary          → Org analytics summary
```

### Abhinav Provides (You May Consume)

```
GET    /api/v1/frontend/config            → Feature flags, UI config
POST   /api/v1/ai/chat                    → AI chat endpoint (if backend)
```

## Coordination Protocols

### 1. Shared Model Changes

When Rudra changes shared models:
1. Rudra creates PR with model changes
2. You review for impact on optimization/allocations/volunteers/deliveries
3. Rudra updates `docs/shared-domain-contracts.md`
4. You update your module types/adapters
5. Coordinated merge

### 2. API Contract Changes

When you add/change APIs:
1. You draft OpenAPI spec in PR
2. Abhinav reviews for frontend integration
3. Rudra reviews for auth/permissions
4. Update `docs/shared-domain-contracts.md`
5. Coordinated merge

### 3. Database Migrations

- Rudra owns migrations for shared tables (users, orgs, memberships, inventory_batches, requests)
- You own migrations for your module tables (optimization_runs, proposed_allocations, etc.)
- Never modify each other's migration files
- Use `depends_on` in Alembic for cross-module dependencies

### 4. Optimization Integration

When Rudra implements the shared repository interfaces:
1. Rudra implements `SnapshotBuilder`, `InventoryBatchRepository`, `RequestRepository` in `app.shared.repositories`
2. You depend on the Protocol interfaces in `app.optimization.interfaces`
3. Wire via dependency injection in FastAPI lifespan
4. Coordinated testing

## Communication Channels

| Purpose | Channel | Frequency |
|---------|---------|-----------|
| Daily sync | Standup | Daily 15min |
| Blockers | Slack #blanket-run-backend | As needed |
| Design reviews | GitHub PR | Per feature |
| Architecture decisions | ADR in `docs/adr/` | As needed |
| Contract changes | Shared doc + Slack | Before implementation |

## Escalation Path

1. **Direct coordination** between module owners (Slack/PR)
2. **Architecture decision** documented in ADR
3. **Team lead** (you) makes final call on backend/infra
4. **Product owner** for scope/priority conflicts

## Current Sprint Focus

| Module | Status | Blockers |
|--------|--------|----------|
| Foundation (Phase 0) | ✅ Complete | - |
| Shared contracts | 🔴 Pending | Rudra to define |
| Optimization DTOs & interfaces | ✅ Complete | Shared contracts |
| Allocations API | ⏳ Ready to start | Shared contracts |
| Volunteers | ⏳ Not started | - |
| Deliveries | ⏳ Not started | - |
| Audit | ⏳ Not started | - |
| Analytics | ⏳ Not started | - |
| AWS CDK | ⏳ Not started | - |

## Phase 1 Deliverables (Completed)

| Deliverable | File | Status |
|-------------|------|--------|
| Updated shared domain contracts | `docs/shared-domain-contracts.md` | ✅ |
| Optimization snapshot DTOs | `app/optimization/schemas.py` | ✅ |
| Repository/service interfaces | `app/optimization/interfaces.py` | ✅ |
| Shared contract protocols | `app/shared/contracts.py` | ✅ |
| Inventory accounting design | `docs/inventory-accounting.md` | ✅ |
| Tests for DTOs | `tests/unit/test_optimization_schemas.py` | ✅ |

## Questions Requiring Rudra Confirmation

### Inventory Accounting (from `docs/inventory-accounting.md`)

1. **Batch Total Immutability**: Is `quantity_total` truly immutable after RECEIVED? Can ADJUSTMENT change it?
2. **Delivered Tracking**: Should `quantity_delivered` be a column on `inventory_batches`, or only tracked via RequestItem fulfillment?
3. **Unit of Measure**: Are conversions needed (e.g., "case" vs "each")? How handled?
4. **Partial Reservation**: Can a single batch be reserved for multiple requests simultaneously?
5. **Location Tracking**: Is `location` on batch sufficient, or do we need bin-level tracking?
6. **Expiration Handling**: When batch expires, are existing reservations auto-released?
7. **Multi-Org Inventory**: Can inventory be shared across organizations? (Current model: no, org-scoped)
8. **Negative Adjustments**: Can ADJUSTMENT reduce `quantity_total` below current `Q_onhand`?
9. **Request Priority Weights**: Exact numeric weights for optimizer priority levels?
10. **Fulfillment Tolerance**: Is partial fulfillment acceptable, or must request items be fully satisfied?

### Shared Model Fields

11. **InventoryBatch.description**: Added to snapshot DTO - confirm field exists on Rudra's model
12. **RequestItem.specifications**: Confirm JSONB field for size/color/etc.
13. **InventoryBatch.metadata**: Confirm JSONB field for extended attributes

### Repository Interfaces

14. **SnapshotBuilder**: Confirm Rudra will implement in shared data layer
15. **RevalidationService**: Confirm ownership (Rudra data layer vs consumer Allocations module)
16. **InventoryMovementRepository**: Confirm Rudra implements for audit trail

### Permissions

17. **Permission Strings**: Confirm the standardized strings in Section 9 of contracts doc
18. **Role-Permission Mapping**: Confirm the matrix in Section 3 matches Rudra's implementation