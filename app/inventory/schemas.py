import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class InventoryBatchBase(BaseModel):
    location_id: uuid.UUID
    item_id: uuid.UUID
    unit_id: uuid.UUID
    condition: str = Field(default='NEW', pattern=r'^(NEW|GOOD|FAIR|DAMAGED|QUARANTINED|EXPIRED)$')
    expiry_date: datetime | None = None
    provenance: str | None = Field(default=None, max_length=500)


class InventoryBatchCreate(InventoryBatchBase):
    on_hand: int = Field(ge=0, default=0)


class InventoryBatchUpdate(BaseModel):
    condition: str | None = Field(default=None, pattern=r'^(NEW|GOOD|FAIR|DAMAGED|QUARANTINED|EXPIRED)$')
    expiry_date: datetime | None = None
    provenance: str | None = Field(default=None, max_length=500)


class InventoryBatchResponse(InventoryBatchBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    state: str
    on_hand: int
    reserved: int
    in_transit: int
    available: int
    total: int
    is_eligible_for_allocation: bool
    created_at: datetime
    updated_at: datetime


class InventoryMovementBase(BaseModel):
    reason: str = Field(pattern=r'^(DONATION_RECEIPT|VERIFICATION_ACCEPTED|VERIFICATION_REJECTED|RESERVATION|PICKUP|DELIVERY|RETURN|ADJUSTMENT_INCREASE|ADJUSTMENT_DECREASE|DAMAGE|EXPIRY|QUARANTINE|RECONCILIATION)$')
    quantity: int = Field(..., description='Positive for incoming, negative for outgoing')
    reference_type: str | None = Field(default=None, max_length=50)
    reference_id: uuid.UUID | None = None
    from_location_id: uuid.UUID | None = None
    to_location_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=1000)


class InventoryMovementCreate(InventoryMovementBase):
    pass


class InventoryMovementResponse(InventoryMovementBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    batch_id: uuid.UUID
    created_by: uuid.UUID | None
    created_at: datetime


class StockAdjustmentCreate(BaseModel):
    batch_id: uuid.UUID
    adjustment: int = Field(..., description='Positive to increase, negative to decrease')
    reason: str = Field(pattern=r'^(ADJUSTMENT_INCREASE|ADJUSTMENT_DECREASE|DAMAGE|EXPIRY|QUARANTINE|RECONCILIATION)$')
    notes: str | None = Field(default=None, max_length=1000)


class StockAdjustmentResponse(BaseModel):
    batch_id: uuid.UUID
    previous_on_hand: int
    new_on_hand: int
    adjustment: int
    movement_id: uuid.UUID


class InventorySummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_batches: int
    total_on_hand: int
    total_reserved: int
    total_in_transit: int
    total_available: int
    by_condition: dict[str, int]
    by_state: dict[str, int]
    expiring_soon: int  # within 30 days
    expired: int


class ReconciliationResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: uuid.UUID
    batch_on_hand: int
    ledger_sum: int
    discrepancy: int
    is_reconciled: bool