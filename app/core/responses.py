from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar('T')


class APIResponse(BaseModel, Generic[T]):
    success: bool = True
    data: T | None = None
    message: str | None = None
    meta: dict[str, Any] | None = None


class ErrorDetail(BaseModel):
    code: str
    message: str
    field: str | None = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail
    meta: dict[str, Any] | None = None


class PaginationMeta(BaseModel):
    page: int = Field(ge=1, default=1)
    page_size: int = Field(ge=1, le=100, default=20)
    total: int = 0
    total_pages: int = 0


class PaginatedResponse(BaseModel, Generic[T]):
    success: bool = True
    data: list[T]
    meta: PaginationMeta
    message: str | None = None


def success_response(data: T | None = None, message: str | None = None, meta: dict[str, Any] | None = None) -> APIResponse[T]:
    return APIResponse(success=True, data=data, message=message, meta=meta)


def error_response(code: str, message: str, field: str | None = None, meta: dict[str, Any] | None = None) -> ErrorResponse:
    return ErrorResponse(success=False, error=ErrorDetail(code=code, message=message, field=field), meta=meta)


def paginated_response(
    data: list[T],
    page: int,
    page_size: int,
    total: int,
    message: str | None = None,
) -> PaginatedResponse[T]:
    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
    return PaginatedResponse(
        success=True,
        data=data,
        meta=PaginationMeta(page=page, page_size=page_size, total=total, total_pages=total_pages),
        message=message,
    )
