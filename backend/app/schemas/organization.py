"""Request and response schemas for organizations and aliases."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.organization import AliasType, OrganizationStatus
from app.schemas.common import PageResponse


def _require_text(value: str, field: str, max_length: int) -> str:
    if value is None:
        raise ValueError(f"{field} cannot be null")
    cleaned = " ".join(str(value).split())
    if not cleaned:
        raise ValueError(f"{field} must not be blank")
    if len(cleaned) > max_length:
        raise ValueError(f"{field} must be at most {max_length} characters")
    return cleaned


def _optional_text(value: str | None, field: str, max_length: int) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).split())
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValueError(f"{field} must be at most {max_length} characters")
    return cleaned


def _optional_website(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > 500:
        raise ValueError("website must be at most 500 characters")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("website must start with http:// or https:// and include a host")
    return cleaned


NameString = Annotated[str, Field(min_length=1, max_length=255)]
CountryString = Annotated[str, Field(min_length=1, max_length=100)]


class OrganizationAliasCreate(BaseModel):
    alias: Annotated[str, Field(min_length=1, max_length=255)]
    alias_type: AliasType = AliasType.OTHER

    @field_validator("alias")
    @classmethod
    def _clean_alias(cls, value: str) -> str:
        return _require_text(value, "alias", 255)


class OrganizationCreate(BaseModel):
    canonical_name: NameString
    registration_identifier: Annotated[str | None, Field(max_length=100)] = None
    identifier_type: Annotated[str | None, Field(max_length=100)] = None
    country: CountryString
    sector: Annotated[str | None, Field(max_length=120)] = None
    address: Annotated[str | None, Field(max_length=500)] = None
    website: Annotated[str | None, Field(max_length=500)] = None
    description: Annotated[str | None, Field(max_length=5000)] = None
    status: OrganizationStatus = OrganizationStatus.ACTIVE
    aliases: Annotated[list[OrganizationAliasCreate], Field(max_length=50)] = []

    @field_validator("canonical_name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        return _require_text(value, "canonical_name", 255)

    @field_validator("registration_identifier")
    @classmethod
    def _clean_identifier(cls, value: str | None) -> str | None:
        return _optional_text(value, "registration_identifier", 100)

    @field_validator("identifier_type")
    @classmethod
    def _clean_identifier_type(cls, value: str | None) -> str | None:
        return _optional_text(value, "identifier_type", 100)

    @field_validator("country")
    @classmethod
    def _clean_country(cls, value: str) -> str:
        return _require_text(value, "country", 100)

    @field_validator("sector")
    @classmethod
    def _clean_sector(cls, value: str | None) -> str | None:
        return _optional_text(value, "sector", 120)

    @field_validator("address")
    @classmethod
    def _clean_address(cls, value: str | None) -> str | None:
        return _optional_text(value, "address", 500)

    @field_validator("website")
    @classmethod
    def _clean_website(cls, value: str | None) -> str | None:
        return _optional_website(value)

    @field_validator("description")
    @classmethod
    def _clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 5000:
            raise ValueError("description must be at most 5000 characters")
        return cleaned

    @field_validator("aliases")
    @classmethod
    def _unique_aliases(cls, value: list[OrganizationAliasCreate]) -> list[OrganizationAliasCreate]:
        seen: set[str] = set()
        for item in value:
            key = item.alias.casefold()
            if key in seen:
                raise ValueError(f"Duplicate alias in request: {item.alias}")
            seen.add(key)
        return value


class OrganizationUpdate(BaseModel):
    """Partial update. Only fields sent by the client are changed."""

    canonical_name: NameString | None = None
    registration_identifier: Annotated[str | None, Field(max_length=100)] = None
    identifier_type: Annotated[str | None, Field(max_length=100)] = None
    country: CountryString | None = None
    sector: Annotated[str | None, Field(max_length=120)] = None
    address: Annotated[str | None, Field(max_length=500)] = None
    website: Annotated[str | None, Field(max_length=500)] = None
    description: Annotated[str | None, Field(max_length=5000)] = None
    status: OrganizationStatus | None = None

    @model_validator(mode="after")
    def _require_at_least_one_field(self) -> OrganizationUpdate:
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        return self

    @field_validator("canonical_name")
    @classmethod
    def _clean_name(cls, value: str | None) -> str:
        return _require_text(value, "canonical_name", 255)

    @field_validator("registration_identifier")
    @classmethod
    def _clean_identifier(cls, value: str | None) -> str | None:
        return _optional_text(value, "registration_identifier", 100)

    @field_validator("identifier_type")
    @classmethod
    def _clean_identifier_type(cls, value: str | None) -> str | None:
        return _optional_text(value, "identifier_type", 100)

    @field_validator("country")
    @classmethod
    def _clean_country(cls, value: str | None) -> str:
        return _require_text(value, "country", 100)

    @field_validator("sector")
    @classmethod
    def _clean_sector(cls, value: str | None) -> str | None:
        return _optional_text(value, "sector", 120)

    @field_validator("address")
    @classmethod
    def _clean_address(cls, value: str | None) -> str | None:
        return _optional_text(value, "address", 500)

    @field_validator("website")
    @classmethod
    def _clean_website(cls, value: str | None) -> str | None:
        return _optional_website(value)

    @field_validator("description")
    @classmethod
    def _clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 5000:
            raise ValueError("description must be at most 5000 characters")
        return cleaned

    @field_validator("status")
    @classmethod
    def _clean_status(cls, value: OrganizationStatus | None) -> OrganizationStatus:
        if value is None:
            raise ValueError("status cannot be null")
        return value


class OrganizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    canonical_name: str
    registration_identifier: str | None
    identifier_type: str | None
    country: str
    sector: str | None
    address: str | None = None
    website: str | None
    description: str | None
    status: OrganizationStatus
    alias_count: int = 0
    source_count: int = 0
    created_at: datetime
    updated_at: datetime


class OrganizationSearchResult(OrganizationRead):
    matched_on: str
    matched_alias: str | None = None


class OrganizationListResponse(PageResponse[OrganizationRead]):
    pass


class OrganizationSearchResponse(PageResponse[OrganizationSearchResult]):
    pass


class OrganizationAliasRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    alias: str
    alias_type: AliasType
    source_document_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class OrganizationAliasListResponse(BaseModel):
    items: list[OrganizationAliasRead]
    total: int
