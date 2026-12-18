from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse

from app.core.responses import error_response


class AppException(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        field: str | None = None,
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.field = field
        super().__init__(message)


class NotFoundError(AppException):
    def __init__(self, resource: str, identifier: str | int):
        super().__init__(
            code='NOT_FOUND',
            message=f'{resource} with id {identifier} not found',
            status_code=status.HTTP_404_NOT_FOUND,
        )


class AuthorizationError(AppException):
    def __init__(self, message: str = 'Not authorized to perform this action'):
        super().__init__(
            code='FORBIDDEN',
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
        )


class ValidationError(AppException):
    def __init__(self, message: str, field: str | None = None):
        super().__init__(
            code='VALIDATION_ERROR',
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            field=field,
        )


class ConflictError(AppException):
    def __init__(self, message: str):
        super().__init__(
            code='CONFLICT',
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )


class AuthenticationError(AppException):
    def __init__(self, message: str = 'Authentication required'):
        super().__init__(
            code='UNAUTHORIZED',
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class BadRequestError(AppException):
    def __init__(self, message: str):
        super().__init__(
            code='BAD_REQUEST',
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(
            code=exc.code,
            message=exc.message,
            field=exc.field,
        ).model_dump(),
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(
            code='HTTP_ERROR',
            message=exc.detail,
        ).model_dump(),
    )


async def validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=error_response(
            code='VALIDATION_ERROR',
            message=str(exc),
        ).model_dump(),
    )
