"""Authentication API endpoints."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import bcrypt
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.dependencies import (
    CurrentUser,
    CurrentOrganization,
    DatabaseSession,
    OrganizationID,
    require_perm,
)
from app.auth.models import (
    Membership,
    MembershipRole,
    Organization,
    OrganizationStatus,
    User,
    UserStatus,
)
from app.auth.service import (
    CognitoAuthProvider,
    UnauthorizedError,
    create_local_dev_token,
    get_current_user_dependency,
    get_current_organization_dependency,
    is_local_dev_auth_enabled,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


class TokenRequest(BaseModel):
    """Token validation request."""

    token: str = Field(..., description="JWT token from Cognito")


class TokenResponse(BaseModel):
    """Token validation response."""

    valid: bool
    user_id: UUID | None = None
    email: str | None = None
    organization_id: UUID | None = None
    role: MembershipRole | None = None
    permissions: list[str] = []


class OrganizationResponse(BaseModel):
    """Organization response."""

    id: UUID
    name: str
    slug: str
    status: str


class DevLoginRequest(BaseModel):
    """Local development login request (disabled in production)."""

    email: str = Field(default="coordinator@blanketrun.local", min_length=3, max_length=255)
    full_name: str = Field(default="Field Coordinator", min_length=1, max_length=255)
    role: MembershipRole = Field(default=MembershipRole.OWNER)


class DevLoginResponse(BaseModel):
    """Local development login response."""

    access_token: str
    token_type: str = "bearer"
    user_id: UUID
    email: str
    full_name: str
    organization_id: UUID
    organization_name: str
    role: MembershipRole


class RegisterRequest(BaseModel):
    """Account registration request for local development."""

    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    organization_name: str | None = Field(default=None, max_length=255)
    role: MembershipRole = Field(default=MembershipRole.MANAGER)


class PasswordLoginRequest(BaseModel):
    """Email + password login request for local development."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


async def _ensure_seed_orgs(db: AsyncSession) -> list[Organization]:
    seed_orgs = [
        ("metro-winter-relief", "Metro Winter Relief Hub"),
        ("northside-shelter", "Northside Emergency Shelter"),
    ]
    orgs: list[Organization] = []
    for slug, name in seed_orgs:
        stmt = select(Organization).where(Organization.slug == slug)
        org = (await db.execute(stmt)).scalar_one_or_none()
        if not org:
            org = Organization(
                id=uuid4(),
                name=name,
                slug=slug,
                status=OrganizationStatus.ACTIVE,
            )
            db.add(org)
            await db.flush()
        orgs.append(org)
    return orgs


@router.post(
    "/register",
    response_model=DevLoginResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new operator account",
    description="Register a new user account locally with hashed password and organization membership.",
)
async def register_account(
    request: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> DevLoginResponse:
    """Register a new local user account and issue a session token."""
    if not is_local_dev_auth_enabled():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Local registration is disabled when Cognito auth is enforced",
        )

    normalized_email = request.email.strip().lower()
    existing = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in instead.",
        )

    password_hash = bcrypt.hashpw(request.password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    orgs = await _ensure_seed_orgs(db)
    primary_org = orgs[0]

    custom_org_name = (request.organization_name or "").strip()
    if custom_org_name:
        base_slug = re.sub(r"[^a-z0-9]+", "-", custom_org_name.lower()).strip("-") or "org"
        slug = base_slug[:80]
        slug_exists = (
            await db.execute(select(Organization).where(Organization.slug == slug))
        ).scalar_one_or_none()
        if slug_exists:
            slug = f"{base_slug[:70]}-{uuid4().hex[:6]}"
        primary_org = Organization(
            id=uuid4(),
            name=custom_org_name,
            slug=slug,
            status=OrganizationStatus.ACTIVE,
        )
        db.add(primary_org)
        await db.flush()
        orgs = [primary_org, *orgs]

    user = User(
        id=uuid4(),
        cognito_sub=f"local-dev:{normalized_email}",
        email=normalized_email,
        full_name=request.full_name.strip(),
        status=UserStatus.ACTIVE,
        meta={"password_hash": password_hash},
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.flush()

    for idx, org in enumerate(orgs):
        role = request.role if idx == 0 else MembershipRole.VIEWER
        membership = Membership(
            id=uuid4(),
            user_id=user.id,
            organization_id=org.id,
            role=role,
            is_active=True,
            permissions=["*"] if role == MembershipRole.OWNER else [],
        )
        db.add(membership)

    await db.commit()
    await db.refresh(user)

    token = create_local_dev_token(user)
    return DevLoginResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        organization_id=primary_org.id,
        organization_name=primary_org.name,
        role=request.role,
    )


@router.post(
    "/login",
    response_model=DevLoginResponse,
    summary="Sign in with email and password",
    description="Authenticate a locally registered user with email and password.",
)
async def login_with_password(
    request: PasswordLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> DevLoginResponse:
    """Authenticate an existing local user via email and password."""
    if not is_local_dev_auth_enabled():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Local password login is disabled when Cognito auth is enforced",
        )

    normalized_email = request.email.strip().lower()
    user = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()

    password_hash = (user.meta or {}).get("password_hash") if user else None
    if not user or not password_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not bcrypt.checkpw(request.password.encode("utf-8"), password_hash.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User account is {user.status.value}",
        )

    user.last_login_at = datetime.now(timezone.utc)

    m_stmt = select(Membership).where(
        Membership.user_id == user.id,
        Membership.is_active == True,
    )
    membership = (await db.execute(m_stmt)).scalars().first()
    if not membership:
        orgs = await _ensure_seed_orgs(db)
        membership = Membership(
            id=uuid4(),
            user_id=user.id,
            organization_id=orgs[0].id,
            role=MembershipRole.MANAGER,
            is_active=True,
        )
        db.add(membership)
        await db.flush()
        org = orgs[0]
    else:
        org = (
            await db.execute(select(Organization).where(Organization.id == membership.organization_id))
        ).scalar_one()

    await db.commit()
    token = create_local_dev_token(user)
    return DevLoginResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        organization_id=org.id,
        organization_name=org.name,
        role=membership.role,
    )


@router.post(
    "/dev-login",
    response_model=DevLoginResponse,
    summary="Local development sign-in",
    description="Sign in locally during development without AWS Cognito. Disabled in production.",
)
async def dev_login(
    request: DevLoginRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> DevLoginResponse:
    """Issue a local dev JWT and ensure seeded organizations & membership exist."""
    if not is_local_dev_auth_enabled():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Local development login is disabled",
        )

    payload = request or DevLoginRequest()
    normalized_email = payload.email.strip().lower()
    cognito_sub = f"local-dev:{normalized_email}"

    # Ensure two active organizations exist for multi-org testing
    seed_orgs = [
        ("metro-winter-relief", "Metro Winter Relief Hub"),
        ("northside-shelter", "Northside Emergency Shelter"),
    ]
    orgs: list[Organization] = []
    for slug, name in seed_orgs:
        stmt = select(Organization).where(Organization.slug == slug)
        org = (await db.execute(stmt)).scalar_one_or_none()
        if not org:
            org = Organization(
                id=uuid4(),
                name=name,
                slug=slug,
                status=OrganizationStatus.ACTIVE,
            )
            db.add(org)
            await db.flush()
        orgs.append(org)

    # Find or create user
    stmt = select(User).where(User.email == normalized_email)
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user:
        user = User(
            id=uuid4(),
            cognito_sub=cognito_sub,
            email=normalized_email,
            full_name=payload.full_name.strip() or normalized_email,
            status=UserStatus.ACTIVE,
        )
        db.add(user)
        await db.flush()
    else:
        user.status = UserStatus.ACTIVE
        if payload.full_name.strip():
            user.full_name = payload.full_name.strip()

    user.last_login_at = datetime.now(timezone.utc)

    # Ensure active memberships exist for all seeded orgs
    primary_membership: Membership | None = None
    for idx, org in enumerate(orgs):
        m_stmt = select(Membership).where(
            Membership.user_id == user.id,
            Membership.organization_id == org.id,
        )
        membership = (await db.execute(m_stmt)).scalar_one_or_none()
        if not membership:
            membership = Membership(
                id=uuid4(),
                user_id=user.id,
                organization_id=org.id,
                role=payload.role,
                is_active=True,
                permissions=["*"] if payload.role == MembershipRole.OWNER else [],
            )
            db.add(membership)
            await db.flush()
        else:
            membership.is_active = True
            if idx == 0:
                membership.role = payload.role
        if idx == 0:
            primary_membership = membership

    await db.commit()
    await db.refresh(user)

    token = create_local_dev_token(user)
    return DevLoginResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        organization_id=orgs[0].id,
        organization_name=orgs[0].name,
        role=primary_membership.role if primary_membership else payload.role,
    )


@router.post(
    "/validate-token",
    response_model=TokenResponse,
    summary="Validate Cognito JWT token",
    description="Validate a Cognito JWT token and return user information.",
)
async def validate_token(
    request: TokenRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Validate a Cognito JWT token."""
    try:
        cognito = CognitoAuthProvider()
        claims = await cognito.validate_token(request.token)

        cognito_sub = claims.get("sub")
        if not cognito_sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing subject",
            )

        stmt = select(User).where(User.cognito_sub == cognito_sub)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            user = User(
                id=uuid4(),
                cognito_sub=cognito_sub,
                email=claims.get("email", ""),
                full_name=claims.get("name", claims.get("email", "Unknown")),
                status=UserStatus.ACTIVE,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)

        if user.status != UserStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"User account is {user.status.value}",
            )

        stmt = select(Membership).where(
            Membership.user_id == user.id,
            Membership.is_active == True,
        )
        result = await db.execute(stmt)
        memberships = result.scalars().all()

        org_id = None
        role = MembershipRole.VIEWER
        if memberships:
            membership = memberships[0]
            org_id = membership.organization_id
            role = membership.role

        return TokenResponse(
            valid=True,
            user_id=user.id,
            email=user.email,
            organization_id=org_id,
            role=role,
            permissions=["inventory:read"],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token validation failed: {str(e)}",
        )


@router.get(
    "/me",
    response_model=dict,
    summary="Get current user info",
    description="Get current authenticated user information.",
)
async def get_current_user_info(
    user: CurrentUser,
    org: CurrentOrganization,
) -> Any:
    """Get current user information."""
    return {
        "user_id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "organization_id": str(org.id),
        "organization_name": org.name,
    }


@router.get(
    "/organizations",
    response_model=list[OrganizationResponse],
    summary="List user's organizations",
    description="List organizations the current user is a member of.",
)
async def list_organizations(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[OrganizationResponse]:
    """List organizations the user is a member of."""
    from app.auth.models import Membership, Organization
    from sqlalchemy import select

    stmt = select(Membership).where(
        Membership.user_id == user.id,
        Membership.is_active == True,
    )
    result = await db.execute(stmt)
    memberships = result.scalars().all()

    org_ids = [m.organization_id for m in memberships]
    if not org_ids:
        return []

    stmt = select(Organization).where(Organization.id.in_(org_ids))
    result = await db.execute(stmt)
    organizations = result.scalars().all()

    return [
        OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            status=org.status.value if hasattr(org.status, 'value') else org.status,
        )
        for org in organizations
    ]


@router.post(
    "/organizations/{org_id}/switch",
    response_model=dict,
    summary="Switch active organization",
    description="Switch the active organization for the current session.",
)
async def switch_organization(
    org_id: UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Switch active organization."""
    from app.auth.models import Membership
    from sqlalchemy import select

    stmt = select(Membership).where(
        Membership.user_id == user.id,
        Membership.organization_id == org_id,
        Membership.is_active == True,
    )
    result = await db.execute(stmt)
    membership = result.scalar_one_or_none()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not a member of this organization",
        )

    return {
        "organization_id": str(org_id),
        "message": "Organization switched successfully",
    }