"""Shared API dependencies and error handling."""

from typing import Annotated

from fastapi import Depends, Header, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.logging import get_logger

logger = get_logger(__name__)


class APIError(Exception):
    """Base API error with structured details."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str | None = None,
        details: dict | None = None,
    ):
        self.message = message
        self.status_code = status_code
        self.code = code or "INTERNAL_ERROR"
        self.details = details or {}
        super().__init__(message)


class ValidationError(APIError):
    """Request validation error."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, status.HTTP_422_UNPROCESSABLE_ENTITY, "VALIDATION_ERROR", details)


class NotFoundError(APIError):
    """Resource not found error."""

    def __init__(self, resource: str, identifier: str | int):
        super().__init__(
            f"{resource} not found",
            status.HTTP_404_NOT_FOUND,
            "NOT_FOUND",
            {"resource": resource, "identifier": str(identifier)},
        )


class ConflictError(APIError):
    """Resource conflict error."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, status.HTTP_409_CONFLICT, "CONFLICT", details)


class UnauthorizedError(APIError):
    """Authentication required error."""

    def __init__(self, message: str = "Authentication required"):
        super().__init__(message, status.HTTP_401_UNAUTHORIZED, "UNAUTHORIZED")


class ForbiddenError(APIError):
    """Authorization failed error."""

    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(message, status.HTTP_403_FORBIDDEN, "FORBIDDEN")


class IdempotencyError(APIError):
    """Idempotency key conflict error."""

    def __init__(self, message: str = "Idempotency key already used with different payload"):
        super().__init__(message, status.HTTP_409_CONFLICT, "IDEMPOTENCY_CONFLICT")


async def api_error_handler(request: Request, exc: APIError) -> None:
    """Log and re-raise API errors for FastAPI exception handlers."""
    logger.error(
        "api_error",
        path=request.url.path,
        method=request.method,
        code=exc.code,
        message=exc.message,
        details=exc.details,
        status_code=exc.status_code,
    )
    raise exc


# Database session dependency
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


# Idempotency key dependency
async def get_idempotency_key(
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> str | None:
    """Extract idempotency key from header."""
    return idempotency_key


IdempotencyKey = Annotated[str | None, Depends(get_idempotency_key)]


# Organization context dependency (development placeholder, production uses Rudra's auth)
async def get_current_organization_id(
    request: Request,
    x_organization_id: Annotated[str | None, Header(alias="X-Organization-ID")] = None,
) -> str:
    """Extract organization ID from header (placeholder for auth integration).

    DEVELOPMENT ONLY: This is a placeholder implementation that reads
    the X-Organization-ID header directly. In production, this MUST be
    replaced with Rudra's actual authentication integration that:
    - Validates JWT tokens from Cognito
    - Verifies user membership in the organization
    - Returns the organization ID from the authenticated user's context

    PRODUCTION REQUIREMENTS:
    - NEVER accept organization ID from request headers/body as proof of identity
    - MUST validate JWT token via Cognito
    - MUST verify user membership in the organization
    - MUST fail closed if authentication is missing/invalid
    - NEVER fall back to "dev-org" in production
    """
    if settings.is_production:
        # PRODUCTION: Fail closed - require actual authentication integration
        raise NotImplementedError(
            "Production authentication not implemented. "
            "Rudra's Cognito/JWT integration must be integrated here. "
            "This endpoint must validate JWT and extract org_id from token claims."
        )

    # DEVELOPMENT ONLY: Allow header-based org ID for local testing
    if not x_organization_id:
        raise UnauthorizedError("X-Organization-ID header required for development")
    return x_organization_id


OrganizationID = Annotated[str, Depends(get_current_organization_id)]


# Pagination dependencies
class PaginationParams:
    """Pagination parameters."""

    def __init__(
        self,
        page: int = 1,
        page_size: int = 20,
        max_page_size: int = 100,
    ):
        self.page = max(1, page)
        self.page_size = min(max(1, page_size), max_page_size)
        self.offset = (self.page - 1) * self.page_size
        self.limit = self.page_size


async def get_pagination(
    page: int = 1,
    page_size: int = 20,
) -> PaginationParams:
    """Get pagination parameters from query."""
    return PaginationParams(page=page, page_size=page_size)


Pagination = Annotated[PaginationParams, Depends(get_pagination)]
