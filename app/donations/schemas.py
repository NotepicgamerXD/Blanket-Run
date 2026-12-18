import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DonationItemBase(BaseModel):
    item_id: uuid.UUID
    unit_id: uuid.UUID
    declared_quantity: int = Field(gt=0)
    condition: str | None = Field(default=None, max_length=50)
    expiry_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


class DonationItemCreate(DonationItemBase):
    pass


class DonationItemUpdate(BaseModel):
    received_quantity: int | None = Field(default=None, ge=0)
    accepted_quantity: int | None = Field(default=None, ge=0)
    rejected_quantity: int | None = Field(default=None, ge=0)
    condition: str | None = Field(default=None, max_length=50)
    expiry_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


class DonationItemResponse(DonationItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    donation_id: uuid.UUID
    received_quantity: int
    accepted_quantity: int
    rejected_quantity: int
    created_at: datetime
    updated_at: datetime


class DonationBase(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)


class DonationCreate(DonationBase):
    items: list[DonationItemCreate] = Field(min_length=1)


class DonationUpdate(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)
    status: str | None = Field(default=None, pattern=r'^(DRAFT|SUBMITTED|COLLECTION_PENDING|RECEIVED|PARTIALLY_VERIFIED|VERIFIED|REJECTED|CANCELLED)$')


class DonationResponse(DonationBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    donor_id: uuid.UUID | None
    status: str
    submitted_at: datetime | None
    received_at: datetime | None
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime
    items: list[DonationItemResponse] = []


class DonationSubmit(BaseModel):
    pass


class DonationReceive(BaseModel):
    items: list[dict[str, Any]] = Field(min_length=1)
    # Each item: {"donation_item_id": uuid, "received_quantity": int, "condition": str | None, "expiry_date": datetime | None, "notes": str | None}


class DonationVerifyItem(BaseModel):
    donation_item_id: uuid.UUID
    accepted_quantity: int = Field(ge=0)
    rejected_quantity: int = Field(ge=0)
    condition: str | None = Field(default=None, max_length=50)
    expiry_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


class DonationVerify(BaseModel):
    items: list[DonationVerifyItem] = Field(min_length=1)


class DonationReject(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class DonationHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    donation_id: uuid.UUID
    status: str
    changed_at: datetime
    changed_by: uuid.UUID | None
    notes: str | None