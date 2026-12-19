import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_organization_membership, require_role
from app.auth.models import Location, Membership, Organization, User
from app.auth.schemas import (
    AuthMeResponse,
    LocationCreate,
    LocationResponse,
    LocationUpdate,
    MembershipCreate,
    MembershipResponse,
    MembershipUpdate,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    UserResponse,
)
from app.core.database import get_db_session
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.common.pagination import PaginationParams, paginate
from app.core.responses import paginated_response, success_response

logger = get_logger(__name__)

router = APIRouter()


@router.get('/me', response_model=AuthMeResponse)
async def get_me(
    user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db_session),
) -> AuthMeResponse:
    # Load memberships with organizations
    result = await db.execute(
        select(Membership, Organization)
        .join(Organization, Membership.organization_id == Organization.id)
        .where(Membership.user_id == user.id, Membership.is_active == True, Organization.is_active == True)
    )
    memberships_data = result.all()

    memberships = []
    current_org = None
    current_role = None

    for membership, org in memberships_data:
        membership_resp = MembershipResponse.model_validate(membership)
        memberships.append(membership_resp)

        if str(membership.organization_id) == user.current_org_id:
            current_org = OrganizationResponse.model_validate(org)
            current_role = membership.role

    return AuthMeResponse(
        user=UserResponse.model_validate(user),
        memberships=memberships,
        current_organization=current_org,
        current_role=current_role,
    )


# Organization endpoints
@router.post('/organizations', response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
async def create_organization(
    org_data: OrganizationCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    # Check slug uniqueness
    result = await db.execute(select(Organization).where(Organization.slug == org_data.slug))
    if result.scalar_one_or_none():
        raise ConflictError(f'Organization with slug {org_data.slug} already exists')

    org = Organization(
        name=org_data.name,
        slug=org_data.slug,
        description=org_data.description,
    )
    db.add(org)
    await db.flush()

    # Add creator as org_admin
    membership = Membership(
        user_id=user.id,
        organization_id=org.id,
        role='org_admin',
    )
    db.add(membership)
    await db.flush()

    logger.info('organization_created', org_id=str(org.id), user_id=str(user.id))
    return OrganizationResponse.model_validate(org)


@router.get('/organizations', response_model=list[OrganizationResponse])
async def list_organizations(
    user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db_session),
    params: PaginationParams = Depends(),
) -> list[OrganizationResponse]:
    # Only return organizations user is a member of
    subq = select(Membership.organization_id).where(
        Membership.user_id == user.id,
        Membership.is_active == True,
    )
    result = await db.execute(
        select(Organization)
        .where(Organization.id.in_(subq), Organization.is_active == True)
        .offset(params.offset())
        .limit(params.limit())
    )
    orgs = result.scalars().all()
    return [OrganizationResponse.model_validate(org) for org in orgs]


@router.get('/organizations/{org_id}', response_model=OrganizationResponse)
async def get_organization(
    org_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError('Organization', org_id)
    return OrganizationResponse.model_validate(org)


@router.patch('/organizations/{org_id}', response_model=OrganizationResponse)
async def update_organization(
    org_id: uuid.UUID,
    org_data: OrganizationUpdate,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    if user.current_membership.role not in ('org_admin', 'platform_admin'):
        raise AuthorizationError('Only organization admins can update organization')

    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError('Organization', org_id)

    update_data = org_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(org, field, value)

    await db.flush()
    logger.info('organization_updated', org_id=str(org_id), user_id=str(user.id))
    return OrganizationResponse.model_validate(org)


# Membership endpoints
@router.get('/organizations/{org_id}/memberships', response_model=list[MembershipResponse])
async def list_memberships(
    org_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
    params: PaginationParams = Depends(),
) -> list[MembershipResponse]:
    if user.current_membership.role not in ('org_admin', 'platform_admin'):
        raise AuthorizationError('Only organization admins can list memberships')

    result = await db.execute(
        select(Membership)
        .where(Membership.organization_id == org_id)
        .offset(params.offset())
        .limit(params.limit())
    )
    memberships = result.scalars().all()
    return [MembershipResponse.model_validate(m) for m in memberships]


@router.post('/organizations/{org_id}/memberships', response_model=MembershipResponse, status_code=status.HTTP_201_CREATED)
async def add_membership(
    org_id: uuid.UUID,
    membership_data: MembershipCreate,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:
    if user.current_membership.role not in ('org_admin', 'platform_admin'):
        raise AuthorizationError('Only organization admins can add members')

    # Check if user exists
    result = await db.execute(select(User).where(User.id == membership_data.user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise NotFoundError('User', membership_data.user_id)

    # Check if membership already exists
    result = await db.execute(
        select(Membership).where(
            Membership.user_id == membership_data.user_id,
            Membership.organization_id == org_id,
        )
    )
    if result.scalar_one_or_none():
        raise ConflictError('User is already a member of this organization')

    membership = Membership(
        user_id=membership_data.user_id,
        organization_id=org_id,
        role=membership_data.role,
    )
    db.add(membership)
    await db.flush()

    logger.info('membership_added', membership_id=str(membership.id), org_id=str(org_id), user_id=str(user.id))
    return MembershipResponse.model_validate(membership)


@router.patch('/organizations/{org_id}/memberships/{membership_id}', response_model=MembershipResponse)
async def update_membership(
    org_id: uuid.UUID,
    membership_id: uuid.UUID,
    membership_data: MembershipUpdate,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:
    if user.current_membership.role not in ('org_admin', 'platform_admin'):
        raise AuthorizationError('Only organization admins can update memberships')

    result = await db.execute(
        select(Membership).where(Membership.id == membership_id, Membership.organization_id == org_id)
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise NotFoundError('Membership', membership_id)

    update_data = membership_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(membership, field, value)

    await db.flush()
    logger.info('membership_updated', membership_id=str(membership_id), org_id=str(org_id), user_id=str(user.id))
    return MembershipResponse.model_validate(membership)


@router.delete('/organizations/{org_id}/memberships/{membership_id}', status_code=status.HTTP_204_NO_CONTENT)
async def remove_membership(
    org_id: uuid.UUID,
    membership_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
) -> None:
    if user.current_membership.role not in ('org_admin', 'platform_admin'):
        raise AuthorizationError('Only organization admins can remove members')

    result = await db.execute(
        select(Membership).where(Membership.id == membership_id, Membership.organization_id == org_id)
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise NotFoundError('Membership', membership_id)

    # Prevent removing the last org_admin
    if membership.role == 'org_admin':
        admin_count = await db.execute(
            select(Membership).where(
                Membership.organization_id == org_id,
                Membership.role == 'org_admin',
                Membership.is_active == True,
            )
        )
        if len(admin_count.scalars().all()) <= 1:
            raise ValidationError('Cannot remove the last organization admin')

    membership.is_active = False
    await db.flush()
    logger.info('membership_removed', membership_id=str(membership_id), org_id=str(org_id), user_id=str(user.id))


# Location endpoints
@router.get('/organizations/{org_id}/locations', response_model=list[LocationResponse])
async def list_locations(
    org_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
    params: PaginationParams = Depends(),
) -> list[LocationResponse]:
    result = await db.execute(
        select(Location)
        .where(Location.organization_id == org_id, Location.is_active == True)
        .offset(params.offset())
        .limit(params.limit())
    )
    locations = result.scalars().all()
    return [LocationResponse.model_validate(loc) for loc in locations]


@router.post('/organizations/{org_id}/locations', response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
async def create_location(
    org_id: uuid.UUID,
    location_data: LocationCreate,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
) -> LocationResponse:
    if user.current_membership.role not in ('org_admin', 'platform_admin', 'operator'):
        raise AuthorizationError('Insufficient permissions to create location')

    location = Location(
        organization_id=org_id,
        name=location_data.name,
        address=location_data.address,
        city=location_data.city,
        state=location_data.state,
        country=location_data.country,
        postal_code=location_data.postal_code,
        latitude=location_data.latitude,
        longitude=location_data.longitude,
    )
    db.add(location)
    await db.flush()

    logger.info('location_created', location_id=str(location.id), org_id=str(org_id), user_id=str(user.id))
    return LocationResponse.model_validate(location)


@router.get('/organizations/{org_id}/locations/{location_id}', response_model=LocationResponse)
async def get_location(
    org_id: uuid.UUID,
    location_id: uuid.UUID,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
) -> LocationResponse:
    result = await db.execute(
        select(Location).where(Location.id == location_id, Location.organization_id == org_id)
    )
    location = result.scalar_one_or_none()
    if not location:
        raise NotFoundError('Location', location_id)
    return LocationResponse.model_validate(location)


@router.patch('/organizations/{org_id}/locations/{location_id}', response_model=LocationResponse)
async def update_location(
    org_id: uuid.UUID,
    location_id: uuid.UUID,
    location_data: LocationUpdate,
    user: Annotated[User, Depends(require_organization_membership)],
    db: AsyncSession = Depends(get_db_session),
) -> LocationResponse:
    if user.current_membership.role not in ('org_admin', 'platform_admin', 'operator'):
        raise AuthorizationError('Insufficient permissions to update location')

    result = await db.execute(
        select(Location).where(Location.id == location_id, Location.organization_id == org_id)
    )
    location = result.scalar_one_or_none()
    if not location:
        raise NotFoundError('Location', location_id)

    update_data = location_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(location, field, value)

    await db.flush()
    logger.info('location_updated', location_id=str(location_id), org_id=str(org_id), user_id=str(user.id))
    return LocationResponse.model_validate(location)
