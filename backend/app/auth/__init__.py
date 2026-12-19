"""Auth module - Organizations, Users, Memberships, and Cognito integration."""

from __future__ import annotations

from app.auth.models import (
    Organization,
    OrganizationStatus,
    User,
    UserStatus,
    Membership,
    MembershipRole,
)
from app.auth.service import (
    AuthService,
    AuthError,
    UnauthorizedError,
    ForbiddenError,
    CognitoAuthProvider,
    AuthService,
    get_current_user_dependency,
    get_current_organization_dependency,
    require_permission,
)

__all__ = [
    # Models
    "Organization",
    "OrganizationStatus",
    "User",
    "UserStatus",
    "Membership",
    "MembershipRole",
    # Service
    "AuthService",
    "AuthError",
    "UnauthorizedError",
    "ForbiddenError",
    "CognitoAuthProvider",
    # Dependencies
    "get_current_user_dependency",
    "get_current_organization_dependency",
    "require_permission",
]