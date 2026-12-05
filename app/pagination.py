"""Bounded page-number pagination for server-side list queries."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100
MAX_PAGE_NUMBER = 10_000

T = TypeVar("T")


class PaginationParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, le=MAX_PAGE_NUMBER)
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


@dataclass(frozen=True)
class Page(Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


def paginate_query(
    session: Session,
    statement: Select,
    params: PaginationParams,
    *,
    order_by,
) -> Page:
    """Apply deterministic ordering and bounded limit/offset to a SQLAlchemy query."""
    count_statement = select(func.count()).select_from(statement.order_by(None).subquery())
    total = int(session.scalar(count_statement) or 0)
    rows = list(
        session.scalars(
            statement.order_by(None)
            .order_by(order_by)
            .offset(params.offset)
            .limit(params.page_size)
        )
    )
    pages = ceil(total / params.page_size) if total else 0
    return Page(
        items=rows,
        total=total,
        page=params.page,
        page_size=params.page_size,
        pages=pages,
    )
