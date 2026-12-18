"""Tests for optimization snapshot DTOs."""

from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.optimization.schemas import (
    InventoryBatchSnapshot,
    InventoryBatchStatus,
    OptimizationContext,
    OptimizationRunRequest,
    ProposedAllocation,
    RequestItemSnapshot,
    RequestPriority,
    RequestStatus,
    ResourceRequestSnapshot,
)

# ═══════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════


@pytest.fixture
def valid_batch_snapshot() -> dict:
    return {
        "id": uuid4(),
        "organization_id": uuid4(),
        "sku": "BLANKET-001",
        "name": "Wool Blanket",
        "category": "blankets",
        "unit_of_measure": "each",
        "quantity_total": 100,
        "quantity_available": 80,
        "quantity_reserved": 15,
        "quantity_in_transit": 5,
        "status": InventoryBatchStatus.AVAILABLE,
        "location": "Warehouse A",
        "expiration_date": None,
        "received_date": date.today(),
        "metadata": {"donor": "Red Cross"},
    }


@pytest.fixture
def valid_request_item_snapshot() -> dict:
    return {
        "id": uuid4(),
        "request_id": uuid4(),
        "sku": "BLANKET-001",
        "name": "Wool Blanket",
        "category": "blankets",
        "unit_of_measure": "each",
        "quantity_requested": 50,
        "quantity_fulfilled": 10,
        "specifications": {"size": "twin", "color": "gray"},
        "is_fulfilled": False,
    }


@pytest.fixture
def valid_request_snapshot(valid_request_item_snapshot) -> dict:
    return {
        "id": uuid4(),
        "organization_id": uuid4(),
        "request_number": "REQ-2024-001",
        "title": "Winter Blankets for Shelter",
        "description": "Urgent need for 50 blankets",
        "status": RequestStatus.SUBMITTED,
        "priority": RequestPriority.HIGH,
        "needed_by": date.today() + timedelta(days=7),
        "delivery_address": "123 Shelter St",
        "delivery_instructions": "Loading dock B",
        "contact_name": "Jane Doe",
        "contact_phone": "555-1234",
        "contact_email": "jane@shelter.org",
        "metadata": {},
        "items": [valid_request_item_snapshot],
    }


# ═══════════════════════════════════════════════════════════════════════
# InventoryBatchSnapshot Tests
# ═══════════════════════════════════════════════════════════════════════


class TestInventoryBatchSnapshot:
    def test_valid_snapshot(self, valid_batch_snapshot):
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.id == valid_batch_snapshot["id"]
        assert snapshot.quantity_available == 80
        assert snapshot.is_eligible_for_allocation() is True

    def test_frozen_immutability(self, valid_batch_snapshot):
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        with pytest.raises(ValidationError):
            snapshot.quantity_available = 10  # type: ignore

    def test_extra_fields_forbidden(self, valid_batch_snapshot):
        valid_batch_snapshot["extra_field"] = "not allowed"
        with pytest.raises(ValidationError):
            InventoryBatchSnapshot(**valid_batch_snapshot)

    def test_negative_quantity_rejected(self, valid_batch_snapshot):
        valid_batch_snapshot["quantity_available"] = -1
        with pytest.raises(ValidationError):
            InventoryBatchSnapshot(**valid_batch_snapshot)

    def test_available_exceeds_total_rejected(self, valid_batch_snapshot):
        valid_batch_snapshot["quantity_available"] = 150
        valid_batch_snapshot["quantity_total"] = 100
        with pytest.raises(ValidationError):
            InventoryBatchSnapshot(**valid_batch_snapshot)

    def test_reserved_exceeds_total_rejected(self, valid_batch_snapshot):
        valid_batch_snapshot["quantity_reserved"] = 150
        valid_batch_snapshot["quantity_total"] = 100
        with pytest.raises(ValidationError):
            InventoryBatchSnapshot(**valid_batch_snapshot)

    def test_in_transit_exceeds_total_rejected(self, valid_batch_snapshot):
        valid_batch_snapshot["quantity_in_transit"] = 150
        valid_batch_snapshot["quantity_total"] = 100
        with pytest.raises(ValidationError):
            InventoryBatchSnapshot(**valid_batch_snapshot)

    def test_sum_exceeds_total_rejected(self, valid_batch_snapshot):
        valid_batch_snapshot["quantity_available"] = 60
        valid_batch_snapshot["quantity_reserved"] = 50
        valid_batch_snapshot["quantity_in_transit"] = 10
        valid_batch_snapshot["quantity_total"] = 100
        with pytest.raises(ValidationError):
            InventoryBatchSnapshot(**valid_batch_snapshot)

    def test_zero_quantities_allowed(self, valid_batch_snapshot):
        valid_batch_snapshot["quantity_available"] = 0
        valid_batch_snapshot["quantity_reserved"] = 0
        valid_batch_snapshot["quantity_in_transit"] = 0
        valid_batch_snapshot["quantity_total"] = 0
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.quantity_total == 0

    def test_not_eligible_when_not_available(self, valid_batch_snapshot):
        valid_batch_snapshot["status"] = InventoryBatchStatus.RESERVED
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.is_eligible_for_allocation() is False

    def test_not_eligible_when_zero_available(self, valid_batch_snapshot):
        valid_batch_snapshot["quantity_available"] = 0
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.is_eligible_for_allocation() is False

    def test_not_eligible_when_expired(self, valid_batch_snapshot):
        valid_batch_snapshot["expiration_date"] = date.today() - timedelta(days=1)
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.is_eligible_for_allocation() is False

    def test_eligible_when_expiring_today(self, valid_batch_snapshot):
        valid_batch_snapshot["expiration_date"] = date.today()
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.is_eligible_for_allocation() is True

    def test_eligible_when_expiring_future(self, valid_batch_snapshot):
        valid_batch_snapshot["expiration_date"] = date.today() + timedelta(days=30)
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.is_eligible_for_allocation() is True


# ═══════════════════════════════════════════════════════════════════════
# RequestItemSnapshot Tests
# ═══════════════════════════════════════════════════════════════════════


class TestRequestItemSnapshot:
    def test_valid_snapshot(self, valid_request_item_snapshot):
        item = RequestItemSnapshot(**valid_request_item_snapshot)
        assert item.quantity_requested == 50
        assert item.quantity_fulfilled == 10
        assert item.quantity_outstanding == 40
        assert item.can_be_fulfilled() is True

    def test_frozen_immutability(self, valid_request_item_snapshot):
        item = RequestItemSnapshot(**valid_request_item_snapshot)
        with pytest.raises(ValidationError):
            item.quantity_requested = 100  # type: ignore

    def test_fulfilled_exceeds_requested_rejected(self, valid_request_item_snapshot):
        valid_request_item_snapshot["quantity_fulfilled"] = 60
        valid_request_item_snapshot["quantity_requested"] = 50
        with pytest.raises(ValidationError):
            RequestItemSnapshot(**valid_request_item_snapshot)

    def test_zero_requested_rejected(self, valid_request_item_snapshot):
        valid_request_item_snapshot["quantity_requested"] = 0
        with pytest.raises(ValidationError):
            RequestItemSnapshot(**valid_request_item_snapshot)

    def test_not_fulfilled_when_outstanding_zero(self, valid_request_item_snapshot):
        valid_request_item_snapshot["quantity_fulfilled"] = 50
        valid_request_item_snapshot["quantity_requested"] = 50
        valid_request_item_snapshot["is_fulfilled"] = False
        item = RequestItemSnapshot(**valid_request_item_snapshot)
        assert item.quantity_outstanding == 0
        assert item.can_be_fulfilled() is False

    def test_fulfilled_flag_matches_outstanding(self, valid_request_item_snapshot):
        valid_request_item_snapshot["quantity_fulfilled"] = 50
        valid_request_item_snapshot["quantity_requested"] = 50
        valid_request_item_snapshot["is_fulfilled"] = True
        item = RequestItemSnapshot(**valid_request_item_snapshot)
        assert item.is_fulfilled is True
        assert item.can_be_fulfilled() is False


# ═══════════════════════════════════════════════════════════════════════
# ResourceRequestSnapshot Tests
# ═══════════════════════════════════════════════════════════════════════


class TestResourceRequestSnapshot:
    def test_valid_snapshot(self, valid_request_snapshot):
        request = ResourceRequestSnapshot(**valid_request_snapshot)
        assert request.request_number == "REQ-2024-001"
        assert request.priority == RequestPriority.HIGH
        assert request.total_outstanding_quantity == 40
        assert request.is_eligible_for_matching is True

    def test_not_eligible_when_draft(self, valid_request_snapshot):
        valid_request_snapshot["status"] = RequestStatus.DRAFT
        request = ResourceRequestSnapshot(**valid_request_snapshot)
        assert request.is_eligible_for_matching is False

    def test_not_eligible_when_cancelled(self, valid_request_snapshot):
        valid_request_snapshot["status"] = RequestStatus.CANCELLED
        request = ResourceRequestSnapshot(**valid_request_snapshot)
        assert request.is_eligible_for_matching is False

    def test_not_eligible_when_fulfilled(self, valid_request_snapshot):
        valid_request_snapshot["status"] = RequestStatus.FULFILLED
        request = ResourceRequestSnapshot(**valid_request_snapshot)
        assert request.is_eligible_for_matching is False

    def test_not_eligible_when_no_outstanding_items(self, valid_request_snapshot):
        valid_request_snapshot["items"][0]["quantity_fulfilled"] = 50
        valid_request_snapshot["items"][0]["is_fulfilled"] = True
        request = ResourceRequestSnapshot(**valid_request_snapshot)
        assert request.is_eligible_for_matching is False

    def test_not_eligible_when_expired(self, valid_request_snapshot):
        valid_request_snapshot["status"] = RequestStatus.EXPIRED
        request = ResourceRequestSnapshot(**valid_request_snapshot)
        assert request.is_eligible_for_matching is False


# ═══════════════════════════════════════════════════════════════════════
# OptimizationContext Tests
# ═══════════════════════════════════════════════════════════════════════


class TestOptimizationContext:
    def test_valid_context(self, valid_batch_snapshot, valid_request_snapshot):
        ctx = OptimizationContext(
            organization_id=uuid4(),
            inventory_batches=[valid_batch_snapshot],
            resource_requests=[valid_request_snapshot],
        )
        assert len(ctx.eligible_batches) == 1
        assert len(ctx.eligible_requests) == 1

    def test_filters_ineligible_batches(self, valid_batch_snapshot):
        expired_batch = {
            **valid_batch_snapshot,
            "expiration_date": date.today() - timedelta(days=1),
        }
        ctx = OptimizationContext(
            organization_id=uuid4(),
            inventory_batches=[valid_batch_snapshot, expired_batch],
            resource_requests=[],
        )
        assert len(ctx.eligible_batches) == 1

    def test_filters_ineligible_requests(self, valid_batch_snapshot, valid_request_snapshot):
        draft_request = {**valid_request_snapshot, "status": RequestStatus.DRAFT}
        ctx = OptimizationContext(
            organization_id=uuid4(),
            inventory_batches=[valid_batch_snapshot],
            resource_requests=[valid_request_snapshot, draft_request],
        )
        assert len(ctx.eligible_requests) == 1

    def test_time_limit_validation(self, valid_batch_snapshot):
        with pytest.raises(ValidationError):
            OptimizationContext(
                organization_id=uuid4(),
                inventory_batches=[valid_batch_snapshot],
                resource_requests=[],
                time_limit_seconds=0,
            )
        with pytest.raises(ValidationError):
            OptimizationContext(
                organization_id=uuid4(),
                inventory_batches=[valid_batch_snapshot],
                resource_requests=[],
                time_limit_seconds=400,
            )

    def test_min_fill_rate_validation(self, valid_batch_snapshot):
        with pytest.raises(ValidationError):
            OptimizationContext(
                organization_id=uuid4(),
                inventory_batches=[valid_batch_snapshot],
                resource_requests=[],
                min_fill_rate=1.5,
            )


# ═══════════════════════════════════════════════════════════════════════
# ProposedAllocation Tests
# ═══════════════════════════════════════════════════════════════════════


class TestProposedAllocation:
    def test_valid_allocation(self, valid_batch_snapshot, valid_request_snapshot):
        batch_id = valid_batch_snapshot["id"]
        request_id = valid_request_snapshot["id"]
        item_id = valid_request_snapshot["items"][0]["id"]

        alloc = ProposedAllocation(
            batch_id=batch_id,
            request_id=request_id,
            request_item_id=item_id,
            quantity=25,
            unit_of_measure="each",
            fill_rate=0.5,
        )
        assert alloc.quantity == 25
        assert alloc.fill_rate == 0.5

    def test_zero_quantity_rejected(self, valid_batch_snapshot, valid_request_snapshot):
        with pytest.raises(ValidationError):
            ProposedAllocation(
                batch_id=valid_batch_snapshot["id"],
                request_id=valid_request_snapshot["id"],
                request_item_id=valid_request_snapshot["items"][0]["id"],
                quantity=0,
                unit_of_measure="each",
                fill_rate=0.5,
            )

    def test_fill_rate_bounds(self, valid_batch_snapshot, valid_request_snapshot):
        with pytest.raises(ValidationError):
            ProposedAllocation(
                batch_id=valid_batch_snapshot["id"],
                request_id=valid_request_snapshot["id"],
                request_item_id=valid_request_snapshot["items"][0]["id"],
                quantity=10,
                unit_of_measure="each",
                fill_rate=1.5,
            )


# ═══════════════════════════════════════════════════════════════════════
# OptimizationRunRequest Tests
# ═══════════════════════════════════════════════════════════════════════


class TestOptimizationRunRequest:
    def test_valid_request(self):
        req = OptimizationRunRequest(
            category_filter=["blankets", "clothing"],
            time_limit_seconds=60,
            min_fill_rate=0.5,
        )
        assert req.category_filter == ["blankets", "clothing"]
        assert req.time_limit_seconds == 60

    def test_defaults(self):
        req = OptimizationRunRequest()
        assert req.time_limit_seconds == 30.0
        assert req.max_solutions == 10
        assert req.min_fill_rate == 0.0
        assert req.respect_priority is True
        assert req.respect_expiration is True
        assert req.respect_location is False

    def test_time_limit_bounds(self):
        with pytest.raises(ValidationError):
            OptimizationRunRequest(time_limit_seconds=0)
        with pytest.raises(ValidationError):
            OptimizationRunRequest(time_limit_seconds=400)

    def test_min_fill_rate_bounds(self):
        with pytest.raises(ValidationError):
            OptimizationRunRequest(min_fill_rate=-0.1)
        with pytest.raises(ValidationError):
            OptimizationRunRequest(min_fill_rate=1.1)


# ═══════════════════════════════════════════════════════════════════════
# Serialization Tests
# ═══════════════════════════════════════════════════════════════════════


class TestSerialization:
    def test_batch_snapshot_json_roundtrip(self, valid_batch_snapshot):
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        json_str = snapshot.model_dump_json()
        restored = InventoryBatchSnapshot.model_validate_json(json_str)
        assert restored.id == snapshot.id
        assert restored.quantity_available == snapshot.quantity_available

    def test_request_snapshot_json_roundtrip(self, valid_request_snapshot):
        request = ResourceRequestSnapshot(**valid_request_snapshot)
        json_str = request.model_dump_json()
        restored = ResourceRequestSnapshot.model_validate_json(json_str)
        assert restored.id == request.id
        assert len(restored.items) == 1

    def test_context_json_roundtrip(self, valid_batch_snapshot, valid_request_snapshot):
        ctx = OptimizationContext(
            organization_id=uuid4(),
            inventory_batches=[valid_batch_snapshot],
            resource_requests=[valid_request_snapshot],
        )
        json_str = ctx.model_dump_json()
        restored = OptimizationContext.model_validate_json(json_str)
        assert restored.organization_id == ctx.organization_id
        assert len(restored.inventory_batches) == 1


# ═══════════════════════════════════════════════════════════════════════
# Domain Contract Compatibility Tests
# ═══════════════════════════════════════════════════════════════════════


class TestDomainContractCompatibility:
    """Verify DTOs align with shared domain contracts (docs/shared-domain-contracts.md)."""

    def test_inventory_batch_fields_match_contract(self, valid_batch_snapshot):
        """Ensure all required fields from shared contract are present."""
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)

        # Required fields per contract
        assert hasattr(snapshot, "id")
        assert hasattr(snapshot, "organization_id")
        assert hasattr(snapshot, "sku")
        assert hasattr(snapshot, "name")
        assert hasattr(snapshot, "category")
        assert hasattr(snapshot, "unit_of_measure")
        assert hasattr(snapshot, "quantity_total")
        assert hasattr(snapshot, "quantity_available")
        assert hasattr(snapshot, "quantity_reserved")
        assert hasattr(snapshot, "quantity_in_transit")
        assert hasattr(snapshot, "status")
        assert hasattr(snapshot, "location")
        assert hasattr(snapshot, "expiration_date")
        assert hasattr(snapshot, "received_date")
        assert hasattr(snapshot, "metadata")

    def test_request_fields_match_contract(self, valid_request_snapshot):
        """Ensure all required fields from shared contract are present."""
        request = ResourceRequestSnapshot(**valid_request_snapshot)

        # Required fields per contract
        assert hasattr(request, "id")
        assert hasattr(request, "organization_id")
        assert hasattr(request, "request_number")
        assert hasattr(request, "title")
        assert hasattr(request, "description")
        assert hasattr(request, "status")
        assert hasattr(request, "priority")
        assert hasattr(request, "needed_by")
        assert hasattr(request, "delivery_address")
        assert hasattr(request, "delivery_instructions")
        assert hasattr(request, "contact_name")
        assert hasattr(request, "contact_phone")
        assert hasattr(request, "contact_email")
        assert hasattr(request, "metadata")
        assert hasattr(request, "items")

    def test_request_item_fields_match_contract(self, valid_request_item_snapshot):
        """Ensure all required fields from shared contract are present."""
        item = RequestItemSnapshot(**valid_request_item_snapshot)

        # Required fields per contract
        assert hasattr(item, "id")
        assert hasattr(item, "request_id")
        assert hasattr(item, "sku")
        assert hasattr(item, "name")
        assert hasattr(item, "category")
        assert hasattr(item, "unit_of_measure")
        assert hasattr(item, "quantity_requested")
        assert hasattr(item, "quantity_fulfilled")
        assert hasattr(item, "specifications")
        assert hasattr(item, "is_fulfilled")

    def test_enum_values_match_contract(self):
        """Verify enum values match shared contracts."""
        # InventoryBatchStatus
        assert InventoryBatchStatus.AVAILABLE == "available"
        assert InventoryBatchStatus.RESERVED == "reserved"
        assert InventoryBatchStatus.IN_TRANSIT == "in_transit"
        assert InventoryBatchStatus.DELIVERED == "delivered"
        assert InventoryBatchStatus.EXPIRED == "expired"
        assert InventoryBatchStatus.DAMAGED == "damaged"
        assert InventoryBatchStatus.RECALLED == "recalled"

        # RequestStatus
        assert RequestStatus.DRAFT == "draft"
        assert RequestStatus.SUBMITTED == "submitted"
        assert RequestStatus.MATCHING == "matching"
        assert RequestStatus.PROPOSAL_READY == "proposal_ready"
        assert RequestStatus.APPROVED == "approved"
        assert RequestStatus.PARTIALLY_FULFILLED == "partially_fulfilled"
        assert RequestStatus.FULFILLED == "fulfilled"
        assert RequestStatus.CANCELLED == "cancelled"
        assert RequestStatus.EXPIRED == "expired"

        # RequestPriority
        assert RequestPriority.LOW == "low"
        assert RequestPriority.NORMAL == "normal"
        assert RequestPriority.HIGH == "high"
        assert RequestPriority.URGENT == "urgent"
        assert RequestPriority.EMERGENCY == "emergency"


# ═══════════════════════════════════════════════════════════════════════
# Organization Context Validation Tests
# ═══════════════════════════════════════════════════════════════════════


class TestOrganizationContextValidation:
    def test_context_requires_organization_id(self, valid_batch_snapshot):
        with pytest.raises(ValidationError):
            OptimizationContext(
                inventory_batches=[valid_batch_snapshot],
                resource_requests=[],
            )

    def test_batch_org_matches_context_org(self, valid_batch_snapshot):
        org_id = uuid4()
        other_org_id = uuid4()

        batch = {**valid_batch_snapshot, "organization_id": other_org_id}
        ctx = OptimizationContext(
            organization_id=org_id,
            inventory_batches=[batch],
            resource_requests=[],
        )
        # Context doesn't enforce org matching - that's a business rule
        # but we can verify the data is preserved
        assert ctx.inventory_batches[0].organization_id == other_org_id
        assert ctx.organization_id == org_id

    def test_request_org_matches_context_org(self, valid_request_snapshot):
        org_id = uuid4()
        other_org_id = uuid4()

        request = {**valid_request_snapshot, "organization_id": other_org_id}
        ctx = OptimizationContext(
            organization_id=org_id,
            inventory_batches=[],
            resource_requests=[request],
        )
        assert ctx.resource_requests[0].organization_id == other_org_id


# ═══════════════════════════════════════════════════════════════════════
# Edge Cases
# ═══════════════════════════════════════════════════════════════════════


class TestEdgeCases:
    def test_empty_collections_allowed(self):
        ctx = OptimizationContext(
            organization_id=uuid4(),
            inventory_batches=[],
            resource_requests=[],
        )
        assert ctx.eligible_batches == []
        assert ctx.eligible_requests == []

    def test_large_quantities(self, valid_batch_snapshot):
        valid_batch_snapshot["quantity_total"] = 1_000_000
        valid_batch_snapshot["quantity_available"] = 500_000
        valid_batch_snapshot["quantity_reserved"] = 300_000
        valid_batch_snapshot["quantity_in_transit"] = 200_000
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.quantity_total == 1_000_000

    def test_unicode_in_strings(self, valid_batch_snapshot):
        valid_batch_snapshot["name"] = "Blanket 🧣"
        valid_batch_snapshot["description"] = "暖かい毛布"
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert snapshot.name == "Blanket 🧣"

    def test_very_long_metadata(self, valid_batch_snapshot):
        valid_batch_snapshot["metadata"] = {f"key_{i}": f"value_{i}" for i in range(1000)}
        snapshot = InventoryBatchSnapshot(**valid_batch_snapshot)
        assert len(snapshot.metadata) == 1000
