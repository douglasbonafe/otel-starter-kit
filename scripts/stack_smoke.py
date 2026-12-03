"""
End-to-end check of the Docker Compose stack: after `otel-starter demo` has
replayed the scenario against the API, the telemetry must be queryable in
each backend, i.e. it really went API -> collector -> Jaeger/Prometheus/Loki.

    docker compose up -d --build
    otel-starter demo
    python scripts/stack_smoke.py
"""

import sys
import time

import httpx

SERVICE = "otel-starter-demo"
TIMEOUT_S = 120


def eventually(description: str, check) -> None:
    deadline = time.monotonic() + TIMEOUT_S
    last = None
    while time.monotonic() < deadline:
        try:
            ok, last = check()
        except httpx.HTTPError as exc:
            ok, last = False, repr(exc)
        if ok:
            print(f"ok   {description}")
            return
        time.sleep(3)
    print(f"FAIL {description}; last observation: {last}")
    sys.exit(1)


def jaeger_has_checkout_traces():
    data = httpx.get(
        "http://localhost:16686/api/traces", params={"service": SERVICE, "limit": 50, "lookback": "1h"}
    ).json()
    outcomes = {
        tag["value"]
        for t in data.get("data") or []
        for span in t["spans"]
        if span["operationName"] == "checkout.place_order"
        for tag in span["tags"]
        if tag["key"] == "shop.order.outcome"
    }
    return {"confirmed", "out_of_stock", "payment_declined"} <= outcomes, sorted(outcomes)


def prometheus_counts_orders():
    data = httpx.get(
        "http://localhost:9090/api/v1/query",
        params={"query": "sum by (shop_order_outcome) (otel_shop_orders_total)"},
    ).json()
    by_outcome = {r["metric"].get("shop_order_outcome"): float(r["value"][1]) for r in data["data"]["result"]}
    return by_outcome.get("confirmed", 0) >= 3 and by_outcome.get("out_of_stock", 0) >= 2, by_outcome


def loki_has_order_logs():
    data = httpx.get(
        "http://localhost:3100/loki/api/v1/query_range",
        params={"query": f'{{service_name="{SERVICE}"}}', "limit": 100, "since": "1h"},
    ).json()
    lines = [line for s in data["data"]["result"] for _, line, *_ in s["values"]]
    confirmed = [line for line in lines if "confirmed" in line]
    return len(confirmed) >= 3, lines[:5]


if __name__ == "__main__":
    eventually("Jaeger has checkout traces for every outcome", jaeger_has_checkout_traces)
    eventually("Prometheus has otel_shop_orders_total by outcome", prometheus_counts_orders)
    eventually("Loki has the order log lines", loki_has_order_logs)
