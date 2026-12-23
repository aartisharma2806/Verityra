"""Versioned API router."""

from fastapi import APIRouter

from app.api.routes import (
    discrepancies,
    entity_candidates,
    evidence,
    organizations,
    procurement,
    relationships,
    reports,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(organizations.router)
api_router.include_router(entity_candidates.router)
api_router.include_router(relationships.router)
api_router.include_router(relationships.organization_router)
api_router.include_router(procurement.router)
api_router.include_router(procurement.organization_router)
api_router.include_router(evidence.router)
api_router.include_router(discrepancies.router)
api_router.include_router(reports.router)
