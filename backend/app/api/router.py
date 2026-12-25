"""Versioned API router.

Authentication and workspace listing routes are public or user-scoped. Every
business route lives under ``/api/v1/workspaces/{workspace_id}`` and requires
an authenticated user with a current membership in that workspace.
"""

from fastapi import APIRouter, Depends

from app.api.deps import get_workspace_context
from app.api.routes import (
    auth,
    discrepancies,
    entity_candidates,
    evidence,
    organizations,
    procurement,
    relationships,
    reports,
    workspaces,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(workspaces.member_router)

workspace_router = APIRouter(
    prefix="/workspaces/{workspace_id}",
    dependencies=[Depends(get_workspace_context)],
)
workspace_router.include_router(organizations.router)
workspace_router.include_router(entity_candidates.router)
workspace_router.include_router(relationships.router)
workspace_router.include_router(relationships.organization_router)
workspace_router.include_router(procurement.router)
workspace_router.include_router(procurement.organization_router)
workspace_router.include_router(evidence.router)
workspace_router.include_router(discrepancies.router)
workspace_router.include_router(reports.router)

api_router.include_router(workspace_router)
