# Inventory Accounting Design

**Status**: Proposed - Requires Rudra Confirmation
**Owner**: Rudra (InventoryBatch, InventoryMovement models)
**Consumers**: Optimization, Allocations, Deliveries, Audit, Analytics

---

## Quantity Definitions

| Term | Symbol | Definition |
|------|--------|------------|
| **Total** | `Q_total` | Total units ever received in this batch (immutable after receipt) |
| **On-Hand** | `Q_onhand` | Physical units currently in storage = `Q_available + Q_reserved` |
| **Available** | `Q_available` | Units free for new reservations = `Q_total - Q_reserved - Q_in_transit` |
| **Reserved** | `Q_reserved` | Units committed to approved allocations, awaiting pickup |
| **In-Transit** | `Q_in_transit` | Units picked up by volunteer, en route to delivery |
| **Delivered** | `Q_delivered` | Units confirmed delivered to recipient (cumulative) |

---

## Fundamental Invariant

```
Q_total = Q_available + Q_reserved + Q_in_transit
```

**Must hold at all times.** Enforced by:
- Database CHECK constraint
- Application-level validation in Allocations module
- Transactional updates with row-level locking

---

## State Transitions

```
                    ┌─────────────────────────────────────┐
                    │                                     ▼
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

### Transition Rules

| From | To | Trigger | Quantity Changes | Preconditions |
|------|-----|---------|------------------|---------------|
| AVAILABLE | RESERVED | Allocation approved | `Q_available -= qty`, `Q_reserved += qty` | `Q_available >= qty` |
| RESERVED | AVAILABLE | Reservation released | `Q_reserved -= qty`, `Q_available += qty` | `Q_reserved >= qty` |
| RESERVED | IN_TRANSIT | Pickup confirmed | `Q_reserved -= qty`, `Q_in_transit += qty` | `Q_reserved >= qty` |
| IN_TRANSIT | RESERVED | Pickup returned | `Q_in_transit -= qty`, `Q_reserved += qty` | `Q_in_transit >= qty` |
| IN_TRANSIT | DELIVERED | Delivery confirmed | `Q_in_transit -= qty` (total unchanged) | `Q_in_transit >= qty` |
| Any | EXPIRED/DAMAGED/RECALLED | Admin action | Move remaining to terminal | Batch not already terminal |

---

## Movement Types & Quantity Accounting

| Movement Type | Q_available | Q_reserved | Q_in_transit | Q_total | Notes |
|--------------|-------------|------------|--------------|---------|-------|
| RECEIVED | +qty | — | — | +qty | Initial receipt |
| RESERVED | -qty | +qty | — | — | Allocation approved |
| RESERVATION_RELEASED | +qty | -qty | — | — | Approval cancelled |
| PICKUP | — | -qty | +qty | — | Volunteer picks up |
| DELIVERY | — | — | -qty | — | **Does not change total** |
| PARTIAL_DELIVERY | — | — | -qty | — | Partial quantity delivered |
| RETURN | — | +qty | -qty | — | Undo pickup |
| ADJUSTMENT | ±qty | ±qty | ±qty | ±qty | Admin correction (audited) |
| EXPIRED | -qty | -qty | -qty | — | Move to terminal |
| DAMAGED | -qty | -qty | -qty | — | Move to terminal |
| RECALLED | -qty | -qty | -qty | — | Move to terminal |

> **Critical**: DELIVERY and PARTIAL_DELIVERY **do not subtract from Q_total**.
> They only move quantity from IN_TRANSIT. The batch total remains unchanged.
> Delivered quantity is tracked cumulatively in the request fulfillment, not the batch.

---

## Request Fulfillment Accounting (Separate from Batch)

| Term | Symbol | Definition |
|------|--------|------------|
| **Requested** | `R_qty` | Quantity requested in RequestItem |
| **Fulfilled** | `F_qty` | Quantity delivered to recipient (cumulative) |
| **Outstanding** | `O_qty` | `R_qty - F_qty` (what still needs delivery) |

### Fulfillment Rules

- `F_qty` only increases on DELIVERY / PARTIAL_DELIVERY
- `F_qty` never decreases (no "un-delivery")
- RequestItem `is_fulfilled = (F_qty >= R_qty)`
- Request `status` transitions based on aggregate fulfillment

---

## Reservation Lifecycle (Allocations Module)

```
Proposal Generated (read-only, no quantity changes)
       │
       ▼
Human Approval ──revalidate──▶ Stock available? Request eligible? Permissions valid?
       │                                    │
       │ No                                 │ Yes
       ▼                                    ▼
Reject                           Reserve (transactional)
                                 Q_available -= qty
                                 Q_reserved += qty
                                 Create InventoryMovement(RESERVED)
                                 Create AllocationReservation
                                 Update RequestItem (no qty change yet)
```

### Idempotency

- Each approval request carries `Idempotency-Key`
- Duplicate key with same payload → return existing reservation
- Duplicate key with different payload → `409 IDEMPOTENCY_CONFLICT`

---

## Pickup & Delivery (Deliveries Module)

### Pickup
```
Volunteer arrives at location
       │
       ▼
Scan/confirm batch + quantity
       │
       ▼
Transaction:
  Q_reserved -= qty
  Q_in_transit += qty
  Create InventoryMovement(PICKUP)
  Update AllocationReservation.status = IN_TRANSIT
  Create Delivery record
```

### Delivery
```
Volunteer arrives at destination
       │
       ▼
Recipient confirms quantity received
       │
       ▼
Transaction:
  Q_in_transit -= qty
  Create InventoryMovement(DELIVERY)
  Update RequestItem.F_qty += qty
  Update AllocationReservation.status = DELIVERED
  Update Delivery record
  
  IF RequestItem.F_qty >= RequestItem.R_qty:
      RequestItem.is_fulfilled = true
  IF all RequestItems fulfilled:
      Request.status = FULFILLED
  ELSE:
      Request.status = PARTIALLY_FULFILLED
```

### Partial Delivery
- Same as delivery but `qty < outstanding`
- Creates PARTIAL_DELIVERY movement
- Remaining quantity stays IN_TRANSIT or returns to RESERVED

### Discrepancy
- If delivered qty ≠ expected qty
- Creates DISCREPANCY audit event
- May trigger ADJUSTMENT movement (admin only)

---

## Cancellation & Returns

### Before Pickup (Reservation Released)
```
AllocationReservation cancelled
       │
       ▼
Transaction:
  Q_reserved -= qty
  Q_available += qty
  Create InventoryMovement(RESERVATION_RELEASED)
  Update AllocationReservation.status = RELEASED
```

### After Pickup (Return)
```
Volunteer returns items
       │
       ▼
Transaction:
  Q_in_transit -= qty
  Q_reserved += qty
  Create InventoryMovement(RETURN)
  Update AllocationReservation.status = RETURNED
  (RequestItem fulfillment unchanged)
```

---

## Expiration, Damage, Recall (Terminal States)

```
Admin marks batch EXPIRED/DAMAGED/RECALLED
       │
       ▼
For each non-zero quantity bucket:
  Create InventoryMovement(EXPIRED|DAMAGED|RECALLED) with negative qty
  Move quantities to zero
  Batch status = terminal
  (Reservations on this batch must be released first)
```

---

## Database Constraints (Proposed)

```sql
-- On inventory_batches table
CHECK (quantity_available >= 0)
CHECK (quantity_reserved >= 0)
CHECK (quantity_in_transit >= 0)
CHECK (quantity_total = quantity_available + quantity_reserved + quantity_in_transit)
CHECK (status IN ('available','reserved','in_transit','delivered','expired','damaged','recalled'))

-- On request_items table
CHECK (quantity_fulfilled >= 0)
CHECK (quantity_fulfilled <= quantity_requested)
```

---

## Concurrency Protection

| Operation | Lock Strategy |
|-----------|---------------|
| Reserve | `SELECT FOR UPDATE` on batch row |
| Release | `SELECT FOR UPDATE` on batch row |
| Pickup | `SELECT FOR UPDATE` on batch + reservation |
| Delivery | `SELECT FOR UPDATE` on batch + reservation + request_item |
| Cancel/Return | `SELECT FOR UPDATE` on batch + reservation |

All quantity mutations happen in single transactions with explicit locking.

---

## Audit Requirements

Every quantity change creates an `InventoryMovement` record with:
- `batch_id`, `organization_id`
- `type` (MovementType enum)
- `quantity` (signed: + for in, - for out)
- `quantity_before`, `quantity_after` (for the affected bucket)
- `reference_type`, `reference_id` (allocation, delivery, etc.)
- `actor_id` (user who triggered)
- `created_at` (UTC)

---

## Questions Requiring Rudra Confirmation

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