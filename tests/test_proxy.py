"""The UI proxy forwards to the right backend URLs and maps failures to 502."""

import httpx

from conftest import make_harness
from otel_starter.config import Settings


def test_trace_search_is_forwarded_to_jaeger_with_query_params():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url)
        return httpx.Response(200, json={"data": [{"traceID": "abc"}]})

    h = make_harness(Settings(_env_file=None, jaeger_api_url="http://jaeger.test:16686"), httpx.MockTransport(handler))
    try:
        resp = h.client.get("/api/telemetry/traces", params={"service": "checkout", "limit": 5})
        assert resp.status_code == 200
        [url] = seen
        assert (url.host, url.port, url.path) == ("jaeger.test", 16686, "/api/traces")
        assert dict(url.params) == {"service": "checkout", "limit": "5", "lookback": "1h"}
    finally:
        h.client.close()


def test_upstream_error_becomes_502():
    h = make_harness(transport=httpx.MockTransport(lambda r: httpx.Response(500, text="boom")))
    try:
        resp = h.client.get("/api/telemetry/metrics/query", params={"q": "up"})
        assert resp.status_code == 502
        assert "upstream error" in resp.json()["detail"]
    finally:
        h.client.close()


def test_stack_status_reports_each_backend():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.port == 3100:
            raise httpx.ConnectError("refused", request=request)
        if request.url.port == 3000:
            return httpx.Response(503)
        return httpx.Response(200, json={})

    h = make_harness(transport=httpx.MockTransport(handler))
    try:
        assert h.client.get("/api/telemetry/status").json() == {
            "jaeger": "up",
            "prometheus": "up",
            "loki": "down",
            "grafana": "degraded",
        }
    finally:
        h.client.close()
