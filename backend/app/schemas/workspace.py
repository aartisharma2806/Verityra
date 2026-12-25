"""Workspace and membership API schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WorkspaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    role: str


class WorkspaceListResponse(BaseModel):
    items: list[WorkspaceRead]


class WorkspaceMemberRead(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    created_at: datetime


class WorkspaceMemberListResponse(BaseModel):
    items: list[WorkspaceMemberRead]
    total: int


class WorkspaceMemberCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: Literal["admin", "analyst", "reviewer"] = Field(
        description="Role for the new member."
    )


class WorkspaceMemberUpdate(BaseModel):
    role: Literal["admin", "analyst", "reviewer"]
