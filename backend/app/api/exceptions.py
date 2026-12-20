"""Global exception handlers for consistent API error responses."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import IntegrityError, OperationalError

from app.api.dependencies import (
    APIError,
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class ErrorResponse:
    """Standard error response format."""

    def __init__(
        self,
        code: str,
        message: str,
        details: dict | None = None,
        request_id: str | None = None,
    ):
        self.code = code
        self.message = message
        self.details = details
        self.request_id = request_id

    def to_dict(self) -> dict:
        result = {"code": self.code, "message": self.message}
        if self.details:
            result["details"] = self.details
        if self.request_id:
            result["request_id"] = self.request_id
        return result


def _get_request_id(request: Request) -> str | None:
    """Extract request ID from headers or generate one."""
    return request.headers.get("X-Request-ID") or getattr(request.state, "request_id", None)


def register_exception_handlers(app: FastAPI) -> None:
    """Register all exception handlers on the FastAPI app."""

    @app.exception_handler(APIError)
    async def api_error_handler(request: Request, exc: APIError) -> JSONResponse:
        request_id = _get_request_id(request)
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                request_id=request_id,
            ).to_dict(),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = _get_request_id(request)
        details = {"errors": exc.errors()}
        logger.warning("validation_error", path=request.url.path, errors=exc.errors())
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=ErrorResponse(
                code="VALIDATION_ERROR",
                message="Request validation failed",
                details=details,
                request_id=request_id,
            ).to_dict(),
        )

    @app.exception_handler(PydanticValidationError)
    async def pydantic_validation_exception_handler(
        request: Request, exc: PydanticValidationError
    ) -> JSONResponse:
        request_id = _get_request_id(request)
        details = {"errors": exc.errors()}
        logger.warning("pydantic_validation_error", path=request.url.path, errors=exc.errors())
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=ErrorResponse(
                code="VALIDATION_ERROR",
                message="Data validation failed",
                details=details,
                request_id=request_id,
            ).to_dict(),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        request_id = _get_request_id(request)
        logger.error("database_integrity_error", path=request.url.path, error=str(exc.orig))
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=ErrorResponse(
                code="CONFLICT",
                message="Database constraint violation",
                details={"constraint": str(exc.orig)},
                request_id=request_id,
            ).to_dict(),
        )

    @app.exception_handler(OperationalError)
    async def operational_error_handler(request: Request, exc: OperationalError) -> JSONResponse:
        request_id = _get_request_id(request)
        logger.error("database_operational_error", path=request.url.path, error=str(exc.orig))
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=ErrorResponse(
                code="SERVICE_UNAVAILABLE",
                message="Database temporarily unavailable",
                request_id=request_id,
            ).to_dict(),
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = _get_request_id(request)
        logger.exception("unhandled_exception", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErrorResponse(
                code="INTERNAL_ERROR",
                message="An unexpected error occurred",
                request_id=request_id,
            ).to_dict(),
        )
