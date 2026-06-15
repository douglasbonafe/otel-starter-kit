"""
Proxy routes that let the Vue.js UI query Jaeger, Prometheus, and Loki
without dealing with CORS or credentials directly.
"""
import logging
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Query

from ...config import settings

logger = logging.getLogger(__name__)
router = APIRouter()
_client = httpx.AsyncClient(timeout=10.0)


async def _get(url: str, params: dict = None) -> Any:
    try:
        resp = await _client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as exc:
        logger.error("Upstream request failed: %s", exc)
        raise HTTPException(status_code=502, detail=f"Upstream error: {exc}")


# ── Jaeger ────────────────────────────────────────────────────────────────────

@router.get("/traces/services")
async def get_services():
    data = await _get(f"{settings.jaeger_api_url}/api/services")
    return data


@router.get("/traces")
async def get_traces(
    service: str = Query(...),
    limit: int = Query(20, ge=1, le=100),
    lookback: str = Query("1h"),
):
    data = await _get(
        f"{settings.jaeger_api_url}/api/traces",
        params={"service": service, "limit": limit, "lookback": lookback},
    )
    return data


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: str):
    data = await _get(f"{settings.jaeger_api_url}/api/traces/{trace_id}")
    return data


# ── Prometheus ────────────────────────────────────────────────────────────────

@router.get("/metrics/query")
async def query_metrics(q: str = Query(...), time: str = Query(None)):
    params = {"query": q}
    if time:
        params["time"] = time
    data = await _get(f"{settings.prometheus_url}/api/v1/query", params=params)
    return data


@router.get("/metrics/query_range")
async def query_metrics_range(
    q: str = Query(...),
    start: str = Query(...),
    end: str = Query(...),
    step: str = Query("60s"),
):
    data = await _get(
        f"{settings.prometheus_url}/api/v1/query_range",
        params={"query": q, "start": start, "end": end, "step": step},
    )
    return data


@router.get("/metrics/labels")
async def list_metric_labels():
    data = await _get(f"{settings.prometheus_url}/api/v1/labels")
    return data


# ── Loki ──────────────────────────────────────────────────────────────────────

@router.get("/logs")
async def get_logs(
    query: str = Query('{job="otel-starter"}'),
    limit: int = Query(50, ge=1, le=500),
    start: str = Query(None),
    end: str = Query(None),
):
    params = {"query": query, "limit": limit}
    if start:
        params["start"] = start
    if end:
        params["end"] = end
    data = await _get(f"{settings.loki_url}/loki/api/v1/query_range", params=params)
    return data


# ── Status ────────────────────────────────────────────────────────────────────

@router.get("/status")
async def get_stack_status():
    """Check connectivity to all backend services."""
    status = {}

    async def ping(name: str, url: str):
        try:
            r = await _client.get(url, timeout=3.0)
            status[name] = "up" if r.status_code < 500 else "degraded"
        except Exception:
            status[name] = "down"

    import asyncio
    await asyncio.gather(
        ping("jaeger", f"{settings.jaeger_api_url}/api/services"),
        ping("prometheus", f"{settings.prometheus_url}/-/ready"),
        ping("loki", f"{settings.loki_url}/ready"),
        ping("grafana", f"{settings.grafana_url}/api/health"),
    )
    return status
