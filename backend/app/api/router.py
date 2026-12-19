"""Versioned API router."""

from fastapi import APIRouter

from app.api.routes import entity_candidates, organizations

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(organizations.router)
api_router.include_router(entity_candidates.router)
