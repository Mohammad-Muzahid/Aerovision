"""AeroVision 3D API entry point. Run with ``make backend`` (uvicorn, auto-reload)."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import __version__
from backend.api import health, v1
from backend.config.settings import Settings, get_settings
from backend.core.logging import configure_logging
from backend.core.middleware import request_context


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json)
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Intelligent Airport Multi-Camera Computer Vision & AI Platform",
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )
    app.middleware("http")(request_context)
    app.include_router(health.router)
    app.include_router(v1.router)
    logging.getLogger("aerovision").info("api started", extra={"environment": settings.environment.value})
    return app


app = create_app()
