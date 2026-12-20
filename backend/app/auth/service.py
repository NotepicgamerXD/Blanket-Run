"""Auth service - Cognito JWT validation and organization membership."""

from __future__ import annotations

import base64
import json
import time
from typing import Any
from uuid import UUID

import jwt
import requests
from jwt import PyJWKClient

from app.auth.models import Membership, MembershipRole, Organization, User, UserStatus
from app.core.config import settings
from app.core.database import SessionFactory
from app.shared.contracts import (
    AuthDependencies,
    MembershipProtocol,
    OrganizationProtocol,
    UserProtocol,
)


class AuthError(Exception):
    """Base auth error."""

    def __init__(self, message: str, code: str = "AUTH_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message)


class UnauthorizedError(AuthError):
    """Authentication failed."""

    def __init__(self, message: str = "Authentication required"):
        super().__init__(message, "UNAUTHORIZED")


class ForbiddenError(AuthError):
    """Authorization failed."""

    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(message, "FORBIDDEN")


class JWKSCache:
    """Cache for JWKS (JSON Web Key Set) from Cognito."""

    def __init__(self):
        self._jwks_client: PyJWKClient | None = None
        self._last_fetch: float = 0
        self._cache_ttl: int = 3600  # 1 hour

    def _get_jwks_url(self) -> str | None:
        """Get JWKS URL from Cognito user pool."""
        if not settings.cognito_user_pool_id or not settings.aws_region:
            return None
        return f"https://cognito-idp.{settings.aws_region}.amazonaws.com/{settings.cognito_user_pool_id}/.well-known/jwks.json"

    async def get_signing_key(self, kid: str) -> jwt.PyJWK | None:
        """Get signing key for key ID."""
        jwks_url = self._get_jwks_url()
        if not jwks_url:
            return None

        # Check cache
        if self._jwks_client is None or (time.time() - self._last_fetch) > self._cache_ttl:
            try:
                self._jwks_client = PyJWKClient(jwks_url)
                self._last_fetch = time.time()
            except Exception:
                return None

        try:
            return self._jwks_client.get_signing_key(kid)
        except Exception:
            return None


_jwks_cache = JWKSCache()

LOCAL_DEV_ISSUER = "blanket-run-local-dev"


def _get_local_dev_secret() -> str:
    """Return signing key for local development auth tokens (never used in production)."""
    return settings.secret_key or "blanket-run-local-dev-secret-key-do-not-use-in-prod"


def is_local_dev_auth_enabled() -> bool:
    """Check whether local development authentication is permitted."""
    return not settings.is_production and settings.auth_provider == "local"


def create_local_dev_token(user: User) -> str:
    """Issue an HS256 JWT for local development sessions."""
    if not is_local_dev_auth_enabled():
        raise ForbiddenError("Local dev auth is disabled")

    now = int(time.time())
    payload = {
        "sub": user.cognito_sub,
        "user_id": str(user.id),
        "email": user.email,
        "name": user.full_name,
        "iss": LOCAL_DEV_ISSUER,
        "iat": now,
        "exp": now + 60 * 60 * 24 * 7,
    }
    return jwt.encode(payload, _get_local_dev_secret(), algorithm="HS256")


def _validate_local_dev_token(token: str) -> dict[str, Any]:
    """Validate an HS256 local development JWT."""
    try:
        return jwt.decode(
            token,
            _get_local_dev_secret(),
            algorithms=["HS256"],
            issuer=LOCAL_DEV_ISSUER,
            options={"verify_signature": True, "verify_exp": True, "verify_iss": True},
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Local dev token has expired")
    except jwt.InvalidTokenError as e:
        raise UnauthorizedError(f"Invalid local dev token: {str(e)}")


class CognitoAuthProvider:
    """Cognito JWT authentication provider."""

    def __init__(self):
        self.audience = settings.cognito_client_id

    async def validate_token(self, token: str) -> dict[str, Any]:
        """Validate JWT token and return claims."""
        if not self.audience:
            raise UnauthorizedError("Cognito client ID not configured")

        try:
            # Decode header to get key ID
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            if not kid:
                raise UnauthorizedError("Token missing key ID")

            # Get signing key
            signing_key = await _jwks_cache.get_signing_key(kid)
            if not signing_key:
                raise UnauthorizedError("Unable to retrieve signing key")

            # Decode and validate signature, expiration, and issuer; check audience/client_id by token_use
            expected_iss = f"https://cognito-idp.{settings.aws_region}.amazonaws.com/{settings.cognito_user_pool_id}"
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=expected_iss,
                options={
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_aud": False,
                    "verify_iss": True,
                },
            )

            token_use = claims.get("token_use")
            if token_use == "id":
                aud = claims.get("aud")
                valid_aud = aud == self.audience or (isinstance(aud, list) and self.audience in aud)
                if not valid_aud:
                    raise UnauthorizedError("Invalid token audience")
            elif token_use == "access":
                if claims.get("client_id") != self.audience:
                    raise UnauthorizedError("Invalid token client_id")
            else:
                raise UnauthorizedError("Invalid token_use claim")

            return claims

        except jwt.ExpiredSignatureError:
            raise UnauthorizedError("Token has expired")
        except jwt.InvalidAudienceError:
            raise UnauthorizedError("Invalid token audience")
        except jwt.InvalidIssuerError:
            raise UnauthorizedError("Invalid token issuer")
        except jwt.InvalidTokenError as e:
            raise UnauthorizedError(f"Invalid token: {str(e)}")


class AuthService(AuthDependencies):
    """Production auth service using Cognito JWT."""

    def __init__(self):
        self.cognito = CognitoAuthProvider()

    async def get_current_user(self) -> UserProtocol:
        """Validate JWT and return current user.
        
        Note: In FastAPI, this would be called via a dependency that extracts
        the Authorization header. Here we provide the core validation logic.
        """
        # This is a protocol method - actual implementation uses FastAPI dependencies
        # The actual implementation is in get_current_user_dependency below
        raise NotImplementedError("Use get_current_user_dependency")

    async def get_current_organization(self) -> OrganizationProtocol:
        """Validate user has active membership and return organization."""
        raise NotImplementedError("Use get_current_organization_dependency")

    def require_permission(self, permission: str) -> Any:
        """Dependency factory for permission checks."""
        raise NotImplementedError("Use require_permission_dependency")


# FastAPI Dependencies
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db


async def get_current_user_dependency(
    authorization: str = Header(None, alias="Authorization"),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Validate JWT and return current user."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header required",
        )

    token = authorization[7:]  # Remove "Bearer "

    claims: dict[str, Any]
    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token header: {str(e)}",
        )

    if is_local_dev_auth_enabled() and header.get("alg") == "HS256":
        try:
            claims = _validate_local_dev_token(token)
        except UnauthorizedError as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=e.message,
            )
    else:
        cognito = CognitoAuthProvider()
        try:
            claims = await cognito.validate_token(token)
        except UnauthorizedError as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=e.message,
            )

    # Extract user identity from claims
    cognito_sub = claims.get("sub")
    if not cognito_sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token: missing subject",
        )

    # Find or create user
    stmt = select(User).where(User.cognito_sub == cognito_sub)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user:
        resolved_email = (
            claims.get("email")
            or claims.get("username")
            or claims.get("cognito:username")
            or f"{cognito_sub}@cognito.local"
        )
        user = User(
            cognito_sub=cognito_sub,
            email=str(resolved_email).lower(),
            full_name=claims.get("name") or str(resolved_email),
            status=UserStatus.ACTIVE,
        )
        db.add(user)
        await db.flush()

        # Ensure first-time Cognito users are attached to an active organization
        from app.auth.models import OrganizationStatus
        from uuid import uuid4

        existing_m = (
            await db.execute(select(Membership).where(Membership.user_id == user.id))
        ).first()
        if not existing_m:
            orgs = (
                await db.execute(
                    select(Organization).where(Organization.status == OrganizationStatus.ACTIVE).limit(2)
                )
            ).scalars().all()
            if not orgs:
                default_org = Organization(
                    id=uuid4(),
                    name="Metro Winter Relief Hub",
                    slug="metro-winter-relief",
                    status=OrganizationStatus.ACTIVE,
                )
                db.add(default_org)
                await db.flush()
                orgs = [default_org]
            for org in orgs:
                db.add(
                    Membership(
                        id=uuid4(),
                        user_id=user.id,
                        organization_id=org.id,
                        role=MembershipRole.MANAGER,
                        is_active=True,
                    )
                )
        await db.commit()
        await db.refresh(user)

    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User account is {user.status.value}",
        )

    return user


async def get_current_organization_dependency(
    user: User = Depends(get_current_user_dependency),
    x_organization_id: str | None = Header(None, alias="X-Organization-ID"),
    db: AsyncSession = Depends(get_db),
) -> Organization:
    """Validate user has active membership and return organization."""
    org_id: UUID | None = None

    if x_organization_id:
        try:
            org_id = UUID(x_organization_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid organization ID format",
            )

    # Find user's active memberships
    stmt = select(Membership).where(
        Membership.user_id == user.id,
        Membership.is_active == True,
    )
    if org_id:
        stmt = stmt.where(Membership.organization_id == org_id)

    result = await db.execute(stmt)
    memberships = result.scalars().all()

    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not a member of any organization",
        )

    # If org_id specified, use that membership; otherwise use first active
    membership = None
    if org_id:
        membership = next((m for m in memberships if m.organization_id == org_id), None)
    else:
        membership = memberships[0]

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not a member of the specified organization",
        )

    # Load organization
    stmt = select(Organization).where(Organization.id == membership.organization_id)
    result = await db.execute(stmt)
    org = result.scalar_one_or_none()

    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    org_status = org.status.value if hasattr(org.status, "value") else org.status
    if org_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Organization is {org_status}",
        )

    return org


def require_permission(permission: str):
    """Dependency factory for permission checks."""
    async def check_permission(
        user: User = Depends(get_current_user_dependency),
        org: Organization = Depends(get_current_organization_dependency),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        """Check if user has the required permission in the organization."""
        # Get user's membership in the organization
        stmt = select(Membership).where(
            Membership.user_id == user.id,
            Membership.organization_id == org.id,
            Membership.is_active == True,
        )
        result = await db.execute(stmt)
        membership = result.scalar_one_or_none()

        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User not a member of organization",
            )

        # Check role-based permissions
        role_permissions = {
            MembershipRole.OWNER: ["*"],
            MembershipRole.ADMIN: [
                "inventory:read", "inventory:write", "inventory:delete",
                "requests:read", "requests:write", "requests:delete",
                "allocations:read", "allocations:approve", "allocations:manage",
                "volunteers:read", "volunteers:assign", "volunteers:manage",
                "deliveries:read", "deliveries:manage",
                "donations:read", "donations:write",
                "audit:read", "analytics:read",
                "org:settings", "org:members",
            ],
            MembershipRole.MANAGER: [
                "inventory:read", "inventory:write",
                "requests:read", "requests:write",
                "allocations:read", "allocations:approve", "allocations:manage",
                "volunteers:read", "volunteers:assign",
                "deliveries:read", "deliveries:manage",
                "donations:read", "donations:write",
                "audit:read", "analytics:read",
            ],
            MembershipRole.VOLUNTEER: [
                "inventory:read",
                "requests:read",
                "allocations:read",
                "volunteers:read",
                "deliveries:read", "deliveries:manage",
            ],
            MembershipRole.VIEWER: [
                "inventory:read",
                "requests:read",
                "allocations:read",
                "volunteers:read",
                "deliveries:read",
                "audit:read", "analytics:read",
            ],
        }

        user_permissions = role_permissions.get(membership.role, [])
        user_permissions.extend(membership.permissions)

        if "*" not in user_permissions and permission not in user_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{permission}' required",
            )

    return check_permission


# Module-level instance for type hints
auth: AuthService = AuthService()