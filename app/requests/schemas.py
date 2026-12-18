import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RequestItemBase(BaseModel):
    item_id: uuid.UUID
    unit_id: uuid.UUID
    requested_quantity: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=1000)


class RequestItemCreate(RequestItemBase):
    pass


class RequestItemUpdate(BaseModel):
    requested_quantity: int | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=1000)


class RequestItemResponse(RequestItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    request_id: uuid.UUID
    allocated_quantity: int
    fulfilled_quantity: int
    remaining_to_allocate: int
    remaining_to_fulfill: int
    is_fully_allocated: bool
    is_fully_fulfilled: bool
    created_at: datetime
    updated_at: datetime


class RequestItemAllocationUpdate(BaseModel):
    allocated_quantity: int = Field(ge=0)


class RequestItemFulfillmentUpdate(BaseModel):
    fulfilled_quantity: int = Field(ge=0)


class ShelterRequestBase(BaseModel):
    delivery_location_id: uuid.UUID
    urgency: str = Field(default='MEDIUM', pattern=r'^(LOW|MEDIUM|HIGH|CRITICAL)$')
    required_by: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class ShelterRequestCreate(ShelterRequestBase):
    items: list[RequestItemCreate] = Field(min_length=1)


class ShelterRequestUpdate(BaseModel):
    delivery_location_id: uuid.UUID | None = None
    urgency: str | None = Field(default=None, pattern=r'^(LOW|MEDIUM|HIGH|CRITICAL)$')
    required_by: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)
    status: str | None = Field(default=None, pattern=r'^(DRAFT|SUBMITTED|UNDER_REVIEW|APPROVED|PARTIALLY_ALLOCATED|FULLY_ALLOCATED|PARTIALLY_FULFILLED|FULFILLED|REJECTED|CANCELLED)$')


class ShelterRequestResponse(ShelterRequestBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    requester_id: uuid.UUID
    status: str
    submitted_at: datetime | None
    reviewed_at: datetime | None
    approved_at: datetime | None
    fulfilled_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    is_active: bool
    can_be_edited: bool
    items: list[RequestItemResponse] = []


class ShelterRequestSubmit(BaseModel):
    pass


class ShelterRequestReview(BaseModel):
    status: str = Field(pattern=r'^(APPROVED|REJECTED)$')
    notes: str | None = Field(default=None, max_length=1000)


class ShelterRequestCancel(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class ShelterRequestHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: uuid.UUID
    status: str
    changed_at: datetime
    changed_by: uuid.UUID | None
    notes: str | None


class AllocationSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: uuid.UUID
    total_items: int
    fully_allocated_items: int
    partially_allocated_items: int
    unallocated_items: int
    total_requested: int
    total_allocated: int
    allocation_percentage: float