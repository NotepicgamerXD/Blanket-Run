from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.cognito import cognito_verifier
from app.auth.local import local_dev_auth
from app.auth.models import User
from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.logging import get_logger

logger = get_logger(__name__)


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db_session),
) -> User:
    settings = get_settings()

    if not authorization:
        raise AuthenticationError('Authorization header required')

    try:
        scheme, token = authorization.split(' ', 1)
    except ValueError:
        raise AuthenticationError('Invalid authorization header format')

    if scheme.lower() != 'bearer':
        raise AuthenticationError('Invalid authentication scheme')

    # Verify token based on auth provider
    if settings.AUTH_PROVIDER == 'cognito':
        payload = await cognito_verifier.verify_token(token)
    elif settings.AUTH_PROVIDER == 'local':
        payload = local_dev_auth.verify_token(token)
    else:
        raise AuthenticationError('Invalid authentication configuration')

    # Extract Cognito sub
    cognito_sub = payload.get('sub')
    if not cognito_sub:
        raise AuthenticationError('Token missing subject claim')

    # Map to internal user
    user = await _get_or_create_user(db, cognito_sub, payload)

    if not user.is_active:
        raise AuthorizationError('User account is deactivated')

    return user


async def _get_or_create_user(
    db: AsyncSession,
    cognito_sub: str,
    payload: dict[str, Any],
) -> User:
    from sqlalchemy import select

    result = await db.execute(select(User).where(User.cognito_sub == cognito_sub))
    user = result.scalar_one_or_none()

    if user:
        # Update user info from token
        user.email = payload.get('email', user.email)
        user.name = payload.get('name', user.name)
        await db.flush()
        return user

    # Create new user (they will need to be added to orgs by an admin)
    user = User(
        cognito_sub=cognito_sub,
        email=payload.get('email', ''),
        name=payload.get('name', ''),
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    logger.info('user_created', user_id=str(user.id), cognito_sub=cognito_sub)
    return user


async def require_organization_membership(
    org_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> User:
    from app.auth.models import Membership

    result = await db.execute(
        select(Membership).where(
            Membership.user_id == user.id,
            Membership.organization_id == org_id,
            Membership.is_active == True,
        )
    )
    membership = result.scalar_one_or_none()

    if not membership:
        raise AuthorizationError(f'User is not a member of organization {org_id}')

    # Attach membership to user for downstream use
    user.current_membership = membership
    user.current_org_id = org_id
    return user


async def _require_role(
    allowed_roles: tuple[str, ...],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> User:
    if not user.current_membership:
        raise AuthorizationError('Organization membership required')

    if user.current_membership.role not in allowed_roles:
        raise AuthorizationError(f'Role {user.current_membership.role} not authorized. Required: {allowed_roles}')

    return user


def require_role(*allowed_roles: str):
    """Factory function that returns a dependency checking for allowed roles."""
    async def role_checker(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db_session),
    ) -> User:
        return await _require_role(allowed_roles, user, db)
    return role_checker


# Convenience dependencies for common role combinations
require_org_admin = require_role('org_admin', 'platform_admin')
require_operator = require_role('operator', 'org_admin', 'platform_admin')
require_coordinator = require_role('coordinator', 'org_admin', 'platform_admin')
require_volunteer = require_role('volunteer', 'coordinator', 'org_admin', 'platform_admin')