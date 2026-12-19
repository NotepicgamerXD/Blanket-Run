import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_organization_membership, require_role
from app.auth.models import User
from app.common.enums import InventoryCondition, InventoryState, MovementReason
from app.core.database import get_db_session
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.common.pagination import PaginationParams
from app.core.responses import paginated_response, success_response
from app.inventory.schemas import (
    InventoryBatchCreate,
    InventoryBatchResponse,
    InventoryBatchUpdate,
    InventoryMovementResponse,
    InventoryMovementCreate,
    StockAdjustmentCreate,
    StockAdjustmentResponse,
    InventorySummaryResponse,
    ReconciliationResult,
)
from app.inventory.service import InventoryService

logger = get_logger(__name__)

router = APIRouter(prefix='/inventory', tags=['inventory'])


def get_inventory_service(db: AsyncSession = Depends(get_db_session)) -> InventoryService:
    return InventoryService(db)


# Batch endpoints
@router.post('/batches', response_model=InventoryBatchResponse, status_code=status.HTTP_201_CREATED)
async def create_batch(
    batch_data: InventoryBatchCreate,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryBatchResponse:
    """Create a new inventory batch (operator+)."""
    batch = await service.create_batch(
        organization_id=user.current_org_id,
        location_id=batch_data.location_id,
        item_id=batch_data.item_id,
        unit_id=batch_data.unit_id,
        on_hand=batch_data.on_hand,
        condition=InventoryCondition(batch_data.condition),
        expiry_date=batch_data.expiry_date,
        provenance=batch_data.provenance,
    )
    return InventoryBatchResponse.model_validate(batch)


@router.get('/batches', response_model=list[InventoryBatchResponse])
async def list_batches(
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    params: Annotated[PaginationParams, Depends()],
    location_id: Annotated[uuid.UUID | None, Query()] = None,
    item_id: Annotated[uuid.UUID | None, Query()] = None,
    condition: Annotated[InventoryCondition | None, Query()] = None,
    state: Annotated[InventoryState | None, Query()] = None,
    eligible_only: Annotated[bool, Query()] = False,
) -> list[InventoryBatchResponse]:
    """List inventory batches with filters."""
    batches, total = await service.list_batches(
        organization_id=user.current_org_id,
        location_id=location_id,
        item_id=item_id,
        condition=condition,
        state=state,
        eligible_only=eligible_only,
        page=params.page,
        page_size=params.page_size,
    )
    return paginated_response(
        data=[InventoryBatchResponse.model_validate(b) for b in batches],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


@router.get('/batches/{batch_id}', response_model=InventoryBatchResponse)
async def get_batch(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryBatchResponse:
    """Get a single inventory batch."""
    batch = await service.get_batch(batch_id, user.current_org_id)
    return InventoryBatchResponse.model_validate(batch)


@router.patch('/batches/{batch_id}', response_model=InventoryBatchResponse)
async def update_batch(
    batch_id: uuid.UUID,
    batch_data: InventoryBatchUpdate,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryBatchResponse:
    """Update batch condition, expiry, or provenance (operator+)."""
    batch = await service.get_batch(batch_id, user.current_org_id)

    update_data = batch_data.model_dump(exclude_unset=True)
    if 'condition' in update_data:
        batch = await service.update_batch_condition(
            batch_id,
            user.current_org_id,
            InventoryCondition(update_data['condition']),
            notes=f'Updated via API by {user.id}',
            created_by=user.id,
        )
        return InventoryBatchResponse.model_validate(batch)

    for field, value in update_data.items():
        setattr(batch, field, value)

    await service.db.flush()
    await service.db.refresh(batch)
    return InventoryBatchResponse.model_validate(batch)


# Stock operations
@router.post('/batches/{batch_id}/add', response_model=InventoryBatchResponse)
async def add_stock(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    quantity: Annotated[int, Query(gt=0, description='Quantity to add')],
    reason: Annotated[MovementReason, Query()] = MovementReason.ADJUSTMENT_INCREASE,
    reference_type: Annotated[str | None, Query()] = None,
    reference_id: Annotated[uuid.UUID | None, Query()] = None,
    notes: Annotated[str | None, Query()] = None,
) -> InventoryBatchResponse:
    """Add stock to a batch."""
    batch = await service.add_stock(
        batch_id=batch_id,
        organization_id=user.current_org_id,
        quantity=quantity,
        reason=reason,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
        created_by=user.id,
    )
    return InventoryBatchResponse.model_validate(batch)


@router.post('/batches/{batch_id}/remove', response_model=InventoryBatchResponse)
async def remove_stock(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    quantity: Annotated[int, Query(gt=0, description='Quantity to remove')],
    reason: Annotated[MovementReason, Query()] = MovementReason.ADJUSTMENT_DECREASE,
    reference_type: Annotated[str | None, Query()] = None,
    reference_id: Annotated[uuid.UUID | None, Query()] = None,
    notes: Annotated[str | None, Query()] = None,
) -> InventoryBatchResponse:
    """Remove stock from a batch."""
    batch = await service.remove_stock(
        batch_id=batch_id,
        organization_id=user.current_org_id,
        quantity=quantity,
        reason=reason,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
        created_by=user.id,
    )
    return InventoryBatchResponse.model_validate(batch)


@router.post('/batches/{batch_id}/reserve', response_model=InventoryBatchResponse)
async def reserve_stock(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    quantity: Annotated[int, Query(gt=0)],
    reference_type: Annotated[str | None, Query()] = None,
    reference_id: Annotated[uuid.UUID | None, Query()] = None,
) -> InventoryBatchResponse:
    """Reserve stock for allocation."""
    batch = await service.reserve_stock(
        batch_id=batch_id,
        organization_id=user.current_org_id,
        quantity=quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        created_by=user.id,
    )
    return InventoryBatchResponse.model_validate(batch)


@router.post('/batches/{batch_id}/release', response_model=InventoryBatchResponse)
async def release_reservation(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    quantity: Annotated[int, Query(gt=0)],
    reference_type: Annotated[str | None, Query()] = None,
    reference_id: Annotated[uuid.UUID | None, Query()] = None,
) -> InventoryBatchResponse:
    """Release a reservation."""
    batch = await service.release_reservation(
        batch_id=batch_id,
        organization_id=user.current_org_id,
        quantity=quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        created_by=user.id,
    )
    return InventoryBatchResponse.model_validate(batch)


@router.post('/batches/{batch_id}/pickup', response_model=InventoryBatchResponse)
async def pickup_stock(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    quantity: Annotated[int, Query(gt=0)],
    to_location_id: Annotated[uuid.UUID | None, Query()] = None,
    reference_type: Annotated[str | None, Query()] = None,
    reference_id: Annotated[uuid.UUID | None, Query()] = None,
) -> InventoryBatchResponse:
    """Record pickup (reserved -> in_transit)."""
    batch = await service.pickup_stock(
        batch_id=batch_id,
        organization_id=user.current_org_id,
        quantity=quantity,
        to_location_id=to_location_id,
        reference_type=reference_type,
        reference_id=reference_id,
        created_by=user.id,
    )
    return InventoryBatchResponse.model_validate(batch)


@router.post('/batches/{batch_id}/deliver', response_model=InventoryBatchResponse)
async def deliver_stock(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    quantity: Annotated[int, Query(gt=0)],
    reference_type: Annotated[str | None, Query()] = None,
    reference_id: Annotated[uuid.UUID | None, Query()] = None,
) -> InventoryBatchResponse:
    """Record delivery (in_transit -> delivered)."""
    batch = await service.deliver_stock(
        batch_id=batch_id,
        organization_id=user.current_org_id,
        quantity=quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        created_by=user.id,
    )
    return InventoryBatchResponse.model_validate(batch)


@router.post('/batches/{batch_id}/adjust', response_model=StockAdjustmentResponse)
async def adjust_stock(
    batch_id: uuid.UUID,
    adjustment_data: StockAdjustmentCreate,
    user: Annotated[User, Depends(require_role('org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> StockAdjustmentResponse:
    """Adjust stock (org_admin+ only)."""
    # Get batch first to capture previous state
    batch = await service.get_batch(batch_id, user.current_org_id)
    previous_on_hand = batch.on_hand

    batch = await service.adjust_stock(
        batch_id=batch_id,
        organization_id=user.current_org_id,
        adjustment=adjustment_data.adjustment,
        reason=MovementReason(adjustment_data.reason),
        notes=adjustment_data.notes,
        created_by=user.id,
    )

    # Get the movement that was just created
    movements, _ = await service.get_movements(
        organization_id=user.current_org_id,
        batch_id=batch_id,
        reference_type='adjustment',
        page=1,
        page_size=1,
    )
    movement_id = movements[0].id if movements else None

    return StockAdjustmentResponse(
        batch_id=batch_id,
        previous_on_hand=previous_on_hand,
        new_on_hand=batch.on_hand,
        adjustment=adjustment_data.adjustment,
        movement_id=movement_id,
    )


# Movement endpoints
@router.get('/batches/{batch_id}/movements', response_model=list[InventoryMovementResponse])
async def list_movements(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    params: Annotated[PaginationParams, Depends()],
    reference_type: Annotated[str | None, Query()] = None,
    reference_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[InventoryMovementResponse]:
    """List movements for a batch."""
    await service.get_batch(batch_id, user.current_org_id)  # Verify access

    movements, total = await service.get_movements(
        organization_id=user.current_org_id,
        batch_id=batch_id,
        reference_type=reference_type,
        reference_id=reference_id,
        page=params.page,
        page_size=params.page_size,
    )
    return paginated_response(
        data=[InventoryMovementResponse.model_validate(m) for m in movements],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


@router.get('/movements', response_model=list[InventoryMovementResponse])
async def list_all_movements(
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    params: Annotated[PaginationParams, Depends()],
    batch_id: Annotated[uuid.UUID | None, Query()] = None,
    reference_type: Annotated[str | None, Query()] = None,
    reference_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[InventoryMovementResponse]:
    """List all movements for organization."""
    movements, total = await service.get_movements(
        organization_id=user.current_org_id,
        batch_id=batch_id,
        reference_type=reference_type,
        reference_id=reference_id,
        page=params.page,
        page_size=params.page_size,
    )
    return paginated_response(
        data=[InventoryMovementResponse.model_validate(m) for m in movements],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


# Summary & Reconciliation
@router.get('/summary', response_model=InventorySummaryResponse)
async def get_summary(
    user: Annotated[User, Depends(require_organization_membership)],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventorySummaryResponse:
    """Get inventory summary for organization."""
    summary = await service.get_summary(user.current_org_id)
    return InventorySummaryResponse(**summary)


@router.get('/batches/{batch_id}/reconcile', response_model=ReconciliationResult)
async def reconcile_batch(
    batch_id: uuid.UUID,
    user: Annotated[User, Depends(require_role('operator', 'org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> ReconciliationResult:
    """Reconcile a single batch (balance vs ledger)."""
    result = await service.reconcile_batch(batch_id, user.current_org_id)
    return ReconciliationResult(**result)


@router.get('/reconcile', response_model=list[ReconciliationResult])
async def reconcile_all(
    user: Annotated[User, Depends(require_role('org_admin', 'platform_admin'))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> list[ReconciliationResult]:
    """Reconcile all batches for organization (org_admin+ only)."""
    results = await service.reconcile_all(user.current_org_id)
    return [ReconciliationResult(**r) for r in results]