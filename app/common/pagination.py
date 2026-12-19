from typing import Generic, TypeVar

from pydantic import BaseModel, Field

from app.core.responses import PaginationMeta, PaginatedResponse

T = TypeVar('T')


class PaginationParams(BaseModel):
    page: int = Field(ge=1, default=1)
    page_size: int = Field(ge=1, le=100, default=20)

    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    def limit(self) -> int:
        return self.page_size


def paginate(
    items: list[T],
    total: int,
    params: PaginationParams,
) -> PaginatedResponse[T]:
    total_pages = (total + params.page_size - 1) // params.page_size if params.page_size > 0 else 0
    return PaginatedResponse(
        success=True,
        data=items,
        meta=PaginationMeta(
            page=params.page,
            page_size=params.page_size,
            total=total,
            total_pages=total_pages,
        ),
    )
