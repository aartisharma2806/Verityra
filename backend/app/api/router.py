"""Versioned API router.

Authentication routes are public. Every business route requires a valid
access token, so an unauthenticated call returns HTTP 401.
"""

from fastapi import APIRouter, Depends

from app.api.deps import require_authenticated_user
from app.api.routes import (
    auth,
    discrepancies,
    entity_candidates,
    evidence,
    organizations,
    procurement,
    relationships,
    reports,
)

api_router = APIRouter(prefix="/api/v1")

# Public routes.
api_router.include_router(auth.router)

# Protected business routes (M1-M6). Workspace and role checks arrive in M7.2.
protected = [Depends(require_authenticated_user)]
api_router.include_router(organizations.router, dependencies=protected)
api_router.include_router(entity_candidates.router, dependencies=protected)
api_router.include_router(relationships.router, dependencies=protected)
api_router.include_router(relationships.organization_router, dependencies=protected)
api_router.include_router(procurement.router, dependencies=protected)
api_router.include_router(procurement.organization_router, dependencies=protected)
api_router.include_router(evidence.router, dependencies=protected)
api_router.include_router(discrepancies.router, dependencies=protected)
api_router.include_router(reports.router, dependencies=protected)
