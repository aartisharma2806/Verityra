"""Verityra API entry point.

Milestone 7.1 adds authentication. Health checks and the auth routes are
public; the M1-M6 domain routes require a bearer access token.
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
APP_VERSION = "0.7.1"


def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_runtime_security()
    application = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description=(
            "Evidence-backed organization intelligence API. "
            "Milestone 7.1: account authentication with Argon2id passwords, "
            "short-lived access tokens and revocable refresh sessions."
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
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Requested-With"],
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
