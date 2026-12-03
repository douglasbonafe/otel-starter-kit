"""
Read-only proxy that lets the Vue UI query Jaeger, Prometheus and Loki
without CORS configuration on those backends.
"""

import asyncio
import logging
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Query, Request

logger = logging.getLogger("otel_starter.proxy")
router = APIRouter()


async def _get(request: Request, url: str, params: dict | None = None) -> Any:
    client: httpx.AsyncClient = request.app.state.http
    try:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as exc:
        logger.error("upstream request failed: %s", exc)
        raise HTTPException(status_code=502, detail=f"upstream error: {exc}") from exc


def _settings(request: Request):
    return request.app.state.settings


@router.get("/traces/services")
async def get_services(request: Request):
    return await _get(request, f"{_settings(request).jaeger_api_url}/api/services")


@router.get("/traces")
async def get_traces(
    request: Request,
    service: str = Query(...),
    limit: int = Query(20, ge=1, le=100),
    lookback: str = Query("1h"),
):
    return await _get(
        request,
        f"{_settings(request).jaeger_api_url}/api/traces",
        params={"service": service, "limit": limit, "lookback": lookback},
    )


@router.get("/traces/{trace_id}")
async def get_trace(request: Request, trace_id: str):
    return await _get(request, f"{_settings(request).jaeger_api_url}/api/traces/{trace_id}")


@router.get("/metrics/query")
async def query_metrics(request: Request, q: str = Query(...)):
    return await _get(request, f"{_settings(request).prometheus_url}/api/v1/query", params={"query": q})


@router.get("/logs")
async def get_logs(
    request: Request,
    query: str = Query('{service_name="otel-starter-demo"}'),
    limit: int = Query(50, ge=1, le=500),
):
    return await _get(
        request,
        f"{_settings(request).loki_url}/loki/api/v1/query_range",
        params={"query": query, "limit": limit},
    )


@router.get("/status")
async def get_stack_status(request: Request) -> dict[str, str]:
    """Reachability of each backend: up, degraded (HTTP 5xx) or down."""
    settings = _settings(request)
    client: httpx.AsyncClient = request.app.state.http
    targets = {
        "jaeger": f"{settings.jaeger_api_url}/api/services",
        "prometheus": f"{settings.prometheus_url}/-/ready",
        "loki": f"{settings.loki_url}/ready",
        "grafana": f"{settings.grafana_url}/api/health",
    }

    async def ping(url: str) -> str:
        try:
            r = await client.get(url, timeout=3.0)
        except httpx.HTTPError:
            return "down"
        return "up" if r.status_code < 500 else "degraded"

    states = await asyncio.gather(*(ping(url) for url in targets.values()))
    return dict(zip(targets, states, strict=True))
