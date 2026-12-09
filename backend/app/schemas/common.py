"""Shared pagination and response schemas."""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class MessageResponse(BaseModel):
    """Simple operational confirmation payload."""

    message: str


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated collection wrapper."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
