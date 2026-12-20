"""Common domain models - Item catalog, categories, and units.

These are canonical shared models used across inventory, requests, and donations.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum as PyEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.base import Base


class ItemCategory(PyEnum):
    """Item categories for classification."""

    BLANKETS = "blankets"
    FOOD = "food"
    WATER = "water"
    MEDICAL = "medical"
    CLOTHING = "clothing"
    HYGIENE = "hygiene"
    SHELTER = "shelter"
    TOOLS = "tools"
    OTHER = "other"


class UnitOfMeasure(PyEnum):
    """Standard units of measure."""

    EACH = "each"
    CASE = "case"
    PALLET = "pallet"
    KILOGRAM = "kg"
    GRAM = "g"
    LITER = "l"
    MILLILITER = "ml"
    METER = "m"
    SQUARE_METER = "m2"


class Item(Base):
    """Item catalog - master definition of items."""

    __tablename__ = "items"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )

    organization_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[ItemCategory] = mapped_column(
        Enum(ItemCategory, native_enum=False),
        nullable=False,
        index=True,
    )
    unit_of_measure: Mapped[UnitOfMeasure] = mapped_column(
        Enum(UnitOfMeasure, native_enum=False),
        nullable=False,
    )

    # Packaging info
    units_per_case: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weight_per_unit_kg: Mapped[float | None] = mapped_column(nullable=True)
    volume_per_unit_m3: Mapped[float | None] = mapped_column(nullable=True)

    # Lifecycle
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    is_perishable: Mapped[bool] = mapped_column(default=False, nullable=False)
    shelf_life_days: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Specifications
    specifications: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # Metadata
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationships
    # batch: Mapped[list["InventoryBatch"]] = relationship(back_populates="item")

    __table_args__ = (
        UniqueConstraint("organization_id", "sku", name="uq_items_org_sku"),
        Index("ix_items_org_category", "organization_id", "category"),
        Index("ix_items_org_active", "organization_id", "is_active"),
    )


def coerce_item_category(value: ItemCategory | str | None) -> ItemCategory:
    """Coerce enum name or value into ItemCategory."""
    if value is None:
        return ItemCategory.OTHER
    if isinstance(value, ItemCategory):
        return value
    cleaned = str(value).strip()
    try:
        return ItemCategory(cleaned.lower())
    except ValueError:
        return ItemCategory[cleaned.upper()]


def coerce_unit_of_measure(value: UnitOfMeasure | str | None) -> UnitOfMeasure:
    """Coerce enum name or value into UnitOfMeasure."""
    if value is None:
        return UnitOfMeasure.EACH
    if isinstance(value, UnitOfMeasure):
        return value
    cleaned = str(value).strip()
    try:
        return UnitOfMeasure(cleaned.lower())
    except ValueError:
        return UnitOfMeasure[cleaned.upper()]
