"""Authentication API endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.dependencies import (
    CurrentUser,
    CurrentOrganization,
    DatabaseSession,
    OrganizationID,
    require_perm,
)
from app.auth.models import MembershipRole, Organization, User
from app.auth.service import (
    CognitoAuthProvider,
    UnauthorizedError,
    get_current_user_dependency,
    get_current_organization_dependency,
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

        # Find or create user
        from sqlalchemy import select
        from app.auth.models import User, UserStatus
        from app.core.database import get_db

        async with get_db() as db:
            stmt = select(User).where(User.cognito_sub == cognito_sub)
            result = await db.execute(stmt)
            user = result.scalar_one_or_none()

            if not user:
                user = User(
                    cognito_sub=cognito_sub,
                    email=claims.get("email", ""),
                    full_name=claims.get("name", claims.get("email", "Unknown")),
                )
                db.add(user)
                await db.commit()
                await db.refresh(user)

            if user.status != UserStatus.ACTIVE:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"User account is {user.status.value}",
                )

            # Get organization membership
            from app.auth.models import Membership, MembershipRole, Organization
            from sqlalchemy import select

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
                permissions=["inventory:read"],  # Simplified for now
            )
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