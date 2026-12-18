# Blanket Run — initial architecture boundaries

## Baseline
- One FastAPI modular monolith; no microservices.
- PostgreSQL is the system of record.
- React + TypeScript frontend.
- Local development must work without AWS credentials.
- Production adapters must fail closed when required production configuration is missing.

## Modules to add after shared-contract review
- `optimization`: OR-Tools CP-SAT proposal generation; read-only against inventory/request snapshots.
- `allocations`: approval, revalidation, idempotency and transactional reservation.
- `volunteers`: volunteer eligibility and task assignment.
- `deliveries`: pickup, transit, delivery, partial delivery, failure and discrepancy events.
- `audit`: append-only actor/action/resource event recording.
- `analytics`: organization-scoped read models and reporting.

## Shared model boundary
Do not independently create duplicate User, Organization, Membership, InventoryBatch, InventoryMovement, Request, RequestItem or authorization models. Agree ownership, relationships, enums, status transitions and API contracts with the teammates responsible for shared domain/authentication before implementing these models.

## Safety invariants
1. Optimizer never reserves or mutates stock.
2. Human approval is required before reservation.
3. Approval revalidates stock, request state, eligibility and permissions in a transaction.
4. Inventory balances cannot become negative; reservations cannot be duplicated.
5. Pickup changes reserved stock to in-transit; delivery must not subtract the same stock a second time.
6. Every state-changing workflow is auditable and organization-scoped.
7. AWS resources are templates only until the team explicitly approves provisioning.
