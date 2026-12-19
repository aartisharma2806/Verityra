"""Configurable relationship type metadata.

Types are stored as portable VARCHAR values with a CHECK constraint. The
enabled list comes from settings so deployments can restrict the accepted
types without a schema change. Shared addresses and procurement participation
are recorded as documented links only; they never imply ownership or control.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.models.relationship import RelationshipType


@dataclass(frozen=True)
class RelationshipTypeInfo:
    value: RelationshipType
    label: str
    directed: bool
    description: str
    caution: str | None


RELATIONSHIP_TYPE_INFO: dict[RelationshipType, RelationshipTypeInfo] = {
    RelationshipType.PARENT_ORGANIZATION: RelationshipTypeInfo(
        value=RelationshipType.PARENT_ORGANIZATION,
        label="Parent organization",
        directed=True,
        description="The source organization is recorded as the parent of the target organization.",
        caution="A recorded parent link comes from the stored evidence. It does not by itself prove control.",
    ),
    RelationshipType.SUBSIDIARY: RelationshipTypeInfo(
        value=RelationshipType.SUBSIDIARY,
        label="Subsidiary",
        directed=True,
        description="The source organization is recorded as a subsidiary of the target organization.",
        caution="A recorded subsidiary link comes from the stored evidence. It does not by itself prove control.",
    ),
    RelationshipType.OWNERSHIP: RelationshipTypeInfo(
        value=RelationshipType.OWNERSHIP,
        label="Ownership",
        directed=True,
        description="The source organization holds a recorded ownership interest in the target organization.",
        caution="Check the evidence for the size and scope of the ownership interest.",
    ),
    RelationshipType.DIRECTOR_LEADERSHIP: RelationshipTypeInfo(
        value=RelationshipType.DIRECTOR_LEADERSHIP,
        label="Director or leadership",
        directed=True,
        description="A recorded director or leadership association between the two organizations.",
        caution="A leadership association does not prove ownership or control.",
    ),
    RelationshipType.SHARED_ADDRESS: RelationshipTypeInfo(
        value=RelationshipType.SHARED_ADDRESS,
        label="Shared address",
        directed=False,
        description="Both organizations are recorded at the same address.",
        caution="A shared address is a documented link. It does not prove ownership or control.",
    ),
    RelationshipType.PROCUREMENT_SUPPLIER: RelationshipTypeInfo(
        value=RelationshipType.PROCUREMENT_SUPPLIER,
        label="Procurement or supplier",
        directed=True,
        description="The source organization is recorded as a supplier to, or procurement partner of, the target organization.",
        caution="A procurement or supplier link does not prove ownership or control.",
    ),
    RelationshipType.OTHER: RelationshipTypeInfo(
        value=RelationshipType.OTHER,
        label="Other documented relationship",
        directed=True,
        description="A documented relationship of another kind. The description states the link.",
        caution="Read the description and evidence before drawing conclusions.",
    ),
}


def all_relationship_types() -> list[RelationshipTypeInfo]:
    return list(RELATIONSHIP_TYPE_INFO.values())


def enabled_relationship_types() -> list[RelationshipTypeInfo]:
    configured = set(get_settings().relationship_enabled_type_list)
    if not configured:
        return all_relationship_types()
    return [info for info in RELATIONSHIP_TYPE_INFO.values() if info.value.value in configured]


def ensure_type_enabled(value: RelationshipType) -> RelationshipTypeInfo:
    info = RELATIONSHIP_TYPE_INFO.get(value)
    if info is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unknown relationship type.",
        )
    if info not in enabled_relationship_types():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Relationship type '{value.value}' is not enabled.",
        )
    return info


def get_type_info(value: RelationshipType) -> RelationshipTypeInfo:
    return RELATIONSHIP_TYPE_INFO[value]


def is_directed(value: RelationshipType) -> bool:
    return RELATIONSHIP_TYPE_INFO[value].directed
