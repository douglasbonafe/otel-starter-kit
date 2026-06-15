import logging
import time
import random
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..config import settings
from ..telemetry import setup_telemetry, shutdown_telemetry, get_tracer, get_meter
from .routes import health, demo, telemetry_proxy

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_telemetry(app=app)
    logger.info("OpenTelemetry initialized", extra={"app": settings.app_name})
    yield
    shutdown_telemetry()


def create_app() -> FastAPI:
    app = FastAPI(
        title="OpenTelemetry Starter Kit",
        version=settings.app_version,
        description="Demo API showing OpenTelemetry instrumentation patterns.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/health", tags=["health"])
    app.include_router(demo.router, prefix="/demo", tags=["demo"])
    app.include_router(telemetry_proxy.router, prefix="/api/telemetry", tags=["telemetry"])

    return app


app = create_app()
