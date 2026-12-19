"""Shared API dependencies."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Query

from app.core.config import get_settings

_settings = get_settings()


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int


def pagination_params(
    page: int = Query(1, ge=1, description="Page number, starting at 1."),
    page_size: int = Query(
        _settings.default_page_size,
        ge=1,
        le=_settings.max_page_size,
        description=f"Items per page (maximum {_settings.max_page_size}).",
    ),
) -> Pagination:
    return Pagination(page=page, page_size=page_size)
