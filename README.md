# OpenTelemetry Starter Kit

> **Demo project, demo pipeline.** This repository is a portfolio demo, so its CI is a demo too. To save GitHub Actions minutes it does not run on every push or pull request: it runs on a schedule, on the 1st and 16th of each month (about every 15 days), and on demand from the Actions tab. To use it as a real gate, add `push` and `pull_request` triggers back to the workflow. GitHub pauses scheduled workflows after 60 days without repository activity; re-enable them from the Actions tab.

A worked example of instrumenting a Python service with OpenTelemetry
traces, metrics and logs, plus the tests that prove the telemetry is right.

The service is the checkout API of **Bean & Burr**, a fictional
coffee-equipment shop (FastAPI, in-memory catalog, inventory and a fake card
processor). Placing an order produces one trace per request, business
metrics by outcome, and log records linked to the trace. A Docker Compose
stack ships the data through an OpenTelemetry Collector to Jaeger,
Prometheus and Loki, with Grafana and a small Vue UI on top.

## Quick start (no Docker)

```bash
make install     # .venv with the pinned dependencies (requirements-dev.txt)
make test        # pytest against in-memory exporters
make simulate    # replays the demo scenario and prints traces, metrics, logs
```

`make simulate` (`otel-starter simulate`) runs seven orders through the real
API in-process: three confirmed, two out of stock, one declined card and one
unknown SKU. It prints each trace as a tree with its `shop.*` attributes and
the metric data points:

```
trace 86d6e7ce817889581ba888520899060d
└── POST /orders {"http.route": "/orders"}
    └── checkout.place_order ERROR {"shop.customer.id": "cus_carol", ..., "shop.order.outcome": "out_of_stock"}
        └── inventory.reserve ERROR {"shop.product.skus": ["BB-SCL-06"]}
```

## Full stack (Docker)

```bash
make up          # collector, Jaeger, Prometheus, Loki, Grafana, API
make demo        # same scenario, over HTTP against http://localhost:8000
```

| UI | URL |
|---|---|
| API docs | http://localhost:8000/docs |
| Jaeger | http://localhost:16686 (service `otel-starter-demo`) |
| Prometheus | http://localhost:9090 (try `sum by (shop_order_outcome) (otel_shop_orders_total)`) |
| Grafana | http://localhost:3000 (Prometheus, Loki and Jaeger data sources provisioned) |
| Vue UI | `make ui-install && make ui-dev`, then http://localhost:5173 |

```
API --OTLP/gRPC--> Collector --OTLP--> Jaeger      (traces)
                             --:8889--> Prometheus (metrics, scraped)
                             --OTLP/HTTP--> Loki   (logs)
```

`python scripts/stack_smoke.py` checks, after `make demo`, that the scenario's
traces, metrics and logs can be queried in Jaeger, Prometheus and Loki.

## What gets emitted

**Trace** per order (the server span comes from the FastAPI instrumentation):

```
POST /orders                    http.route, http.status_code
└── checkout.place_order        shop.customer.id, shop.order.line_count, shop.order.item_count,
    │                           shop.order.total_cents, shop.order.id, shop.order.outcome
    ├── inventory.reserve       shop.product.skus; event "out_of_stock" with sku/requested/available
    ├── payment.authorize       shop.payment.provider, amount_cents, outcome, decline_reason;
    │                           event "inventory.released" when the card is declined
    └── order.persist           shop.order.id
```

Failed orders set span status `ERROR` on the step that failed and on
`checkout.place_order`; later steps are not started.

**Metrics**: `shop.orders` (counter, attribute `shop.order.outcome` =
confirmed / out_of_stock / payment_declined / unknown_product),
`shop.order.value` (histogram in USD, confirmed orders only),
`shop.items.sold` (counter per `shop.product.sku`), plus the FastAPI
instrumentation's `http.server.duration`.

**Logs**: one record per order from the `otel_starter` logger (INFO when
confirmed, WARN with the reason when rejected), carrying the trace and span
id of the request. All three signals share the resource attributes
`service.name`, `service.version` and `deployment.environment.name`.

## Tests

The tests build the app with in-memory exporters
(`InMemorySpanExporter`, `InMemoryMetricReader`, `InMemoryLogRecordExporter`)
and drive it in-process, so they check what the SDK would actually export:

| File | Checks |
|---|---|
| `tests/test_traces.py` | span tree and parent/child links, exact attributes, ERROR status and events on out-of-stock and declined card, stock restored after a decline, resource attributes, health/proxy routes not traced |
| `tests/test_metrics.py` | counter values by outcome, histogram count/sum/min/max in USD, units sold per SKU, HTTP duration metric per status |
| `tests/test_logs.py` | log body and severity, trace/span id equal to the order's span, resource on log records |
| `tests/test_telemetry_setup.py` | sample rate 0 drops traces but keeps metrics and logs, invalid rates rejected, parent-based sampler, log handler removed on shutdown |
| `tests/test_shop_domain.py` | totals, all-or-nothing reservations, payment rules, request validation |
| `tests/test_proxy.py` | UI proxy forwards to the configured Jaeger URL and parameters, maps upstream errors to 502, reports backend status |
| `tests/test_cli.py` | `otel-starter simulate` end to end |
| `ui/tests/telemetry.test.js` | Jaeger trace → nested span list, trace summary, Loki response parsing (OTLP severity), number formatting |

Expected values in the tests are written out by hand from the catalog
(e.g. 1 grinder at $189.00 + 2 bags at $15.99 = 22098 cents), not computed
by the code under test.

## CI

`.github/workflows/ci.yml`, on the 1st and 16th of each month and on demand, no secrets:

- **python**: ruff, pytest, `otel-starter simulate`;
- **ui**: `npm ci`, vitest, `vite build`;
- **stack**: validates the collector config with the collector image, starts
  the Compose stack, replays the scenario and runs `scripts/stack_smoke.py`.

## Configuration

Environment variables (or `.env`, see `.env.example`): `APP_NAME`,
`APP_ENV`, `OTLP_ENDPOINT` (default `http://localhost:4317`),
`TRACE_SAMPLE_RATE` (0 to 1, parent-based), `METRIC_EXPORT_INTERVAL_MS`,
and the backend URLs used by the UI proxy (`JAEGER_API_URL`,
`PROMETHEUS_URL`, `LOKI_URL`, `GRAFANA_URL`).

To instrument your own code the same way, see
`src/otel_starter/telemetry.py` (providers, exporters passed in rather than
hard-coded) and `src/otel_starter/shop/checkout.py` (manual spans, events,
status and instruments).

## Design notes and limits

- Each app instance owns its providers instead of relying on the global
  ones, which is what lets every test start from clean exporters.
  Production (`create_app()` with no arguments) also registers them
  globally.
- Shop state is in memory and resets on restart; the payment gateway is a
  deterministic fake keyed on test tokens (`tok_chargeDeclined`,
  `tok_insufficientFunds`, a $2,000 limit).
- Span attributes use a `shop.*` namespace rather than official semantic
  conventions, since there are none for checkout flows.
- Grafana has data sources but no prebuilt dashboards.
- The Compose stack is for local exploration (no persistence, anonymous
  Grafana viewer access, insecure OTLP).

## License

MIT
