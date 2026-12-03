from __future__ import annotations

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from ..config import Settings
from ..shop.checkout import CheckoutService
from ..telemetry import Telemetry, setup_telemetry
from .routes import health, shop, telemetry_proxy


def create_app(
    settings: Settings | None = None,
    telemetry: Telemetry | None = None,
    upstream_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """
    Application factory. With no arguments it exports over OTLP to the
    collector (``uvicorn otel_starter.api.app:create_app --factory``); tests
    pass a Telemetry built on in-memory exporters and a mock transport for
    the backend proxy.
    """
    settings = settings or Settings()
    if telemetry is None:
        telemetry = setup_telemetry(settings, set_global=True)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        await app.state.http.aclose()
        telemetry.shutdown()

    app = FastAPI(
        title="Bean & Burr checkout API",
        version=settings.app_version,
        description="Example service instrumented with OpenTelemetry traces, metrics and logs.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.telemetry = telemetry
    app.state.checkout = CheckoutService(telemetry.tracer(), telemetry.meter())
    app.state.http = httpx.AsyncClient(timeout=10.0, transport=upstream_transport)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router, prefix="/health", tags=["health"])
    app.include_router(shop.router, tags=["shop"])
    app.include_router(telemetry_proxy.router, prefix="/api/telemetry", tags=["telemetry"])

    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=telemetry.tracer_provider,
        meter_provider=telemetry.meter_provider,
        excluded_urls="health,api/telemetry",
        exclude_spans=["receive", "send"],
    )
    return app
