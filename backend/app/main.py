"""Verityra API entry point.

Milestone 6 exposes the health checks and the M1-M6 domain routes: Organization
Intelligence, entity resolution, relationships, procurement, the Evidence
Explorer, discrepancy review and research reports. Authentication is not built yet.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.router import api_router
from app.core.config import get_settings
from app.core.database import get_db

APP_NAME = "Verityra API"
APP_VERSION = "0.6.0"


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description=(
            "Evidence-backed organization intelligence API. "
            "Milestone 6: Evidence Explorer, explainable discrepancy detection and source-linked research reports."
        ),
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Requested-With"],
    )

    @application.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        """Liveness check. Does not touch the database."""
        return {"status": "ok", "service": "verityra-api", "version": APP_VERSION}

    @application.get("/health/ready", tags=["system"])
    def readiness(db: Annotated[Session, Depends(get_db)]):
        """Readiness check. Verifies the database connection."""
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(
                status_code=503,
                content={"status": "error", "database": "unavailable"},
            )
        return {"status": "ok", "database": "ok"}

    application.include_router(api_router)
    return application


app = create_app()
