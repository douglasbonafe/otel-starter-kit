# OpenTelemetry Starter Kit

A production-ready reference implementation for adding OpenTelemetry observability to a Python service. Ships with a full local stack (traces, metrics, logs, dashboards) and a Vue.js UI so you can explore telemetry data without leaving the project.

---

## What You Get

| Signal  | Collection            | Storage     | UI               |
|---------|-----------------------|-------------|------------------|
| Traces  | OTLP gRPC / HTTP      | Jaeger      | Jaeger UI + Vue  |
| Metrics | OTLP → Prometheus     | Prometheus  | Grafana + Vue    |
| Logs    | OTLP → Loki           | Loki        | Grafana + Vue    |

**Stack components:**

- **FastAPI** backend with full automatic + manual OpenTelemetry instrumentation
- **Typer CLI** (`otel-starter`) to manage the stack and send test signals
- **Vue 3 + Vite** dashboard to inspect traces, metrics, and logs in one place
- **OTEL Collector** (contrib) as the central telemetry pipeline
- **Jaeger** for distributed tracing
- **Prometheus** for metrics
- **Loki + Promtail** for log aggregation
- **Grafana** with pre-provisioned datasources

---

## Architecture

```
  Your App / CLI
       |
       | OTLP gRPC (port 4317)
       v
 ┌─────────────────────────────────────────┐
 │          OpenTelemetry Collector         │
 │                                          │
 │  receivers:  otlp (grpc + http)          │
 │  processors: memory_limiter, batch       │
 │  exporters:                              │
 │    traces  → Jaeger (OTLP gRPC 14250)   │
 │    metrics → Prometheus (scrape :8889)  │
 │    logs    → Loki (push :3100)          │
 └─────────────────────────────────────────┘
       |              |              |
       v              v              v
   Jaeger         Prometheus       Loki
   :16686          :9090           :3100
       \              |              /
        \             v             /
         \──────► Grafana ◄────────/
                   :3000
                     ^
                     |
             Vue.js UI (:5173)
              proxies → FastAPI (:8000)
              FastAPI proxies → Jaeger/Prometheus/Loki
```

---

## Prerequisites

- **Docker** 24+ with the Compose plugin (`docker compose`)
- **Python** 3.11+
- **Node.js** 18+ (for the Vue UI)
- Ports free: 4317, 4318, 8000, 8888, 8889, 9090, 3000, 3100, 5173, 16686

---

## Quick Start (5 minutes)

### 1. Clone and install

```bash
git clone https://github.com/your-org/otel-starter-kit
cd otel-starter-kit
pip install -e ".[dev]"
```

### 2. Create your .env

```bash
otel-starter init
# Creates .env from .env.example — edit if needed
```

### 3. Start the observability stack

```bash
otel-starter up
# Starts: otel-collector, jaeger, prometheus, loki, promtail, grafana, api
```

Wait about 15–20 seconds for all containers to become healthy.

### 4. Generate sample telemetry

```bash
otel-starter demo --runs 20
```

### 5. Explore

| URL                           | What you see                        |
|-------------------------------|-------------------------------------|
| http://localhost:5173         | Vue.js dashboard (start here)       |
| http://localhost:8000/docs    | FastAPI interactive API docs        |
| http://localhost:16686        | Jaeger trace explorer               |
| http://localhost:9090         | Prometheus query UI                 |
| http://localhost:3000         | Grafana dashboards (admin/admin)    |

---

## Project Structure

```
otel-starter-kit/
├── src/
│   ├── otel_starter/           # Python package
│   │   ├── __init__.py
│   │   ├── config.py           # Pydantic Settings (reads .env)
│   │   ├── telemetry.py        # OTEL provider setup (traces/metrics/logs)
│   │   ├── __main__.py         # python -m otel_starter
│   │   └── api/
│   │       ├── app.py          # FastAPI app factory + lifespan
│   │       └── routes/
│   │           ├── health.py           # GET /health
│   │           ├── demo.py             # Demo instrumentation endpoints
│   │           └── telemetry_proxy.py  # Proxy to Jaeger/Prometheus/Loki
│   └── cli/
│       └── main.py             # Typer CLI (otel-starter command)
├── ui/                         # Vue 3 + Vite frontend
│   ├── src/
│   │   ├── main.js
│   │   ├── App.vue             # Layout + sidebar + stack status
│   │   └── views/
│   │       ├── Dashboard.vue   # Quick actions + external UI links
│   │       ├── Traces.vue      # Jaeger trace search
│   │       ├── MetricsView.vue # Prometheus query UI
│   │       └── LogsView.vue    # Loki log viewer
│   ├── index.html
│   ├── vite.config.js
│   └── package.json
├── dashboards/
│   └── grafana/
│       └── provisioning/       # Auto-provisioned datasources + dashboards
├── docker-compose.yml
├── otel-collector-config.yaml
├── prometheus.yml
├── promtail-config.yaml
├── Dockerfile
├── Makefile
├── pyproject.toml
├── requirements.txt
└── .env.example
```

---

## CLI Reference

The `otel-starter` command is your main interface for managing the stack.

### `otel-starter init`

Generate a `.env` file from the template.

```bash
otel-starter init                  # Creates .env (fails if exists)
otel-starter init --force          # Overwrite existing .env
otel-starter init --env-file /tmp/custom.env
```

### `otel-starter up`

Start the full Docker Compose stack in the background.

```bash
otel-starter up                    # Detached (default)
otel-starter up --no-detach        # Foreground (see logs)
otel-starter up --build            # Rebuild the API image first
```

After `up`, the CLI prints all service URLs.

### `otel-starter down`

Stop the stack.

```bash
otel-starter down                  # Stop containers (keep volumes)
otel-starter down --volumes        # Also delete Prometheus/Grafana data
```

### `otel-starter status`

Check health of all services via the API proxy.

```bash
otel-starter status
otel-starter status --api-url http://my-server:8000
```

Output example:
```
┌──────────────┬────────┐
│ Service      │ Status │
├──────────────┼────────┤
│ Jaeger       │ up     │
│ Prometheus   │ up     │
│ Loki         │ up     │
│ Grafana      │ up     │
└──────────────┴────────┘
```

### `otel-starter trace`

Emit a test span directly to the OTLP collector. Useful for verifying your collector
is receiving data without running the full API.

```bash
otel-starter trace                              # Default operation name
otel-starter trace my-operation                 # Custom name
otel-starter trace deploy-event --service ci-pipeline
otel-starter trace checkout --attrs '{"user.id":"u-123","cart.items":"3"}'
```

After running, check: http://localhost:16686/search?service=otel-starter-cli

### `otel-starter metric`

Emit a counter increment to the OTLP collector.

```bash
otel-starter metric                             # cli.test.counter += 1
otel-starter metric my.app.deploys 1
otel-starter metric my.app.errors 3 --labels '{"env":"prod","region":"us-east"}'
```

After running, wait ~15s then check: http://localhost:9090

### `otel-starter demo`

Fire a mix of realistic requests against the API to generate traces, metrics, and logs.

```bash
otel-starter demo                              # 5 requests (default)
otel-starter demo --runs 50                    # 50 requests
otel-starter demo --api-url http://prod:8000   # Against a remote API
```

The demo alternates between:
- `POST /demo/order` — multi-span trace (inventory + payment + DB)
- `GET /demo/simulate/slow` — variable latency
- `GET /demo/simulate/load` — burst of small spans

### `otel-starter logs`

Tail recent log lines from Loki via the API proxy.

```bash
otel-starter logs                              # Last 20 lines
otel-starter logs --limit 100
```

---

## Vue.js UI Guide

Start the UI in development mode:

```bash
cd ui
npm install
npm run dev
# Open http://localhost:5173
```

The UI auto-proxies API calls to `http://localhost:8000`, which in turn proxies to Jaeger, Prometheus, and Loki. No CORS configuration needed.

### Dashboard

The main page shows:
- **Stat cards** — request count, error count (updated as you click buttons)
- **Quick Actions** — buttons to trigger demo orders, slow requests, load tests, and errors
- **Result box** — shows the JSON response from the last action
- **External UI links** — direct links to Jaeger, Prometheus, Grafana

### Traces

- Select a service from the dropdown (auto-populated from Jaeger)
- Choose a time window (1h / 3h / 24h)
- Click a trace row to expand its spans with durations
- Span depth is indicated by left indentation

### Metrics

- Type any PromQL query and press Enter or click Run
- Use preset buttons for common queries:
  - `otel_demo_requests_total` — counter by endpoint
  - `histogram_quantile(0.99, ...)` — P99 latency
  - `otel_demo_active_operations` — gauge
- Results show metric name, labels as badges, value, and timestamp

### Logs

- Query uses LogQL syntax (same as Grafana Loki)
- Filter by log level (all / error / warn / info / debug) without re-fetching
- Log lines are color-coded by severity
- "Scroll to bottom" button jumps to newest entries

---

## Configuration (.env Reference)

All settings are read from `.env` via `pydantic-settings`. Environment variables
override `.env` values, so Docker Compose overrides work without modifying the file.

| Variable            | Default                                        | Description                              |
|---------------------|------------------------------------------------|------------------------------------------|
| `APP_NAME`          | `otel-starter-demo`                            | Service name in telemetry                |
| `APP_VERSION`       | `0.1.0`                                        | Shown in health check and resource attrs |
| `APP_ENV`           | `development`                                  | Sets `deployment.environment` attribute  |
| `HOST`              | `0.0.0.0`                                      | API bind address                         |
| `PORT`              | `8000`                                         | API port                                 |
| `DEBUG`             | `false`                                        | Enable uvicorn reload                    |
| `OTLP_ENDPOINT`     | `http://localhost:4317`                        | OTLP gRPC collector address              |
| `OTLP_INSECURE`     | `true`                                         | Skip TLS (set false in production)       |
| `JAEGER_API_URL`    | `http://localhost:16686`                       | Jaeger HTTP API base URL                 |
| `PROMETHEUS_URL`    | `http://localhost:9090`                        | Prometheus HTTP API base URL             |
| `LOKI_URL`          | `http://localhost:3100`                        | Loki HTTP push/query base URL            |
| `GRAFANA_URL`       | `http://localhost:3000`                        | Grafana health check URL                 |
| `TRACE_SAMPLE_RATE` | `1.0`                                          | 1.0 = 100% sampling, 0.1 = 10%          |
| `CORS_ORIGINS`      | `["http://localhost:5173","http://localhost:3000"]` | Allowed CORS origins (JSON list)   |

---

## Instrumenting Your Own App

The patterns in this kit are ready to copy into your production code.

### 1. Initialize at startup

```python
# In your FastAPI lifespan or startup event:
from otel_starter.telemetry import setup_telemetry, shutdown_telemetry

@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_telemetry(app=app)   # instruments FastAPI + requests automatically
    yield
    shutdown_telemetry()
```

### 2. Manual span creation

```python
from otel_starter.telemetry import get_tracer

tracer = get_tracer("myapp.orders")

def process_order(order_id: str):
    with tracer.start_as_current_span("process_order") as span:
        span.set_attribute("order.id", order_id)
        span.set_attribute("order.source", "web")

        # Nested span
        with tracer.start_as_current_span("validate_order") as child:
            child.add_event("validation_started")
            # ... your logic
            child.add_event("validation_passed")

        span.set_attribute("order.status", "confirmed")
```

### 3. Recording exceptions

```python
from opentelemetry import trace

with tracer.start_as_current_span("risky_operation") as span:
    try:
        do_something_risky()
    except Exception as exc:
        span.record_exception(exc)
        span.set_status(trace.StatusCode.ERROR, str(exc))
        raise
```

### 4. Custom metrics

```python
from otel_starter.telemetry import get_meter

meter = get_meter("myapp.billing")

# Counter — only goes up
payments_counter = meter.create_counter(
    name="billing.payments.total",
    description="Total payment attempts",
    unit="1",
)

# Histogram — for latency, sizes
payment_duration = meter.create_histogram(
    name="billing.payment.duration",
    description="Payment processing time",
    unit="ms",
)

# UpDownCounter — can go up or down
active_sessions = meter.create_up_down_counter(
    name="billing.active_sessions",
    description="Current active checkout sessions",
    unit="1",
)

# Usage:
payments_counter.add(1, {"provider": "stripe", "currency": "usd"})
payment_duration.record(142.3, {"provider": "stripe", "status": "success"})
active_sessions.add(1)
# ... later:
active_sessions.add(-1)
```

### 5. Structured logging with trace context

Because `setup_telemetry()` calls `LoggingInstrumentor`, every Python log record
is automatically enriched with the current `trace_id` and `span_id`:

```python
import logging
logger = logging.getLogger(__name__)

# These log records are shipped to Loki AND include trace context
logger.info("Order created", extra={"order_id": "ORD-123", "user_id": "u-456"})
logger.error("Payment failed", exc_info=True, extra={"payment_id": "PAY-789"})
```

You can correlate a log line in Grafana Loki with its trace in Jaeger using
the `trace_id` field that appears automatically on every log record.

---

## Sampling

In development, `TRACE_SAMPLE_RATE=1.0` captures every request. In production,
set a lower rate to reduce cost:

```bash
# .env
TRACE_SAMPLE_RATE=0.1   # Sample 10% of traces
```

The sampler is `TraceIdRatioBased`, which is deterministic — the same trace ID
will always be sampled or dropped consistently, even across services.

For head-based sampling at the collector level, see the [OTEL Collector tail
sampling processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor).

---

## Adding a Grafana Dashboard

Place a JSON dashboard file in `dashboards/grafana/`. Grafana picks it up via
the provisioning configuration and loads it on startup (and every 30 seconds).

Example queries for a starter dashboard:

```promql
# Request rate (per second, 5m window)
rate(otel_demo_requests_total[5m])

# P50 / P95 / P99 latency
histogram_quantile(0.50, rate(otel_demo_request_duration_bucket[5m]))
histogram_quantile(0.95, rate(otel_demo_request_duration_bucket[5m]))
histogram_quantile(0.99, rate(otel_demo_request_duration_bucket[5m]))

# Error rate
rate(otel_demo_requests_total{status="error"}[5m])

# Active operations (gauge)
otel_demo_active_operations
```

---

## Development

### Running without Docker

```bash
# Terminal 1 — start just the backend services
docker compose up otel-collector jaeger prometheus loki grafana -d

# Terminal 2 — run API in reload mode
pip install -e ".[dev]"
uvicorn otel_starter.api.app:app --reload --port 8000

# Terminal 3 — run Vue UI
cd ui && npm install && npm run dev
```

### Running tests

```bash
pytest tests/ -v
```

### Linting

```bash
ruff check src/
ruff format src/
```

### Rebuilding the API Docker image

```bash
otel-starter up --build
# or
docker compose build api && docker compose up -d api
```

---

## Production Considerations

1. **TLS** — Set `OTLP_INSECURE=false` and configure certificates for the collector.
2. **Authentication** — The collector contrib image supports OIDC and basic auth for receivers.
3. **Sampling** — Use tail sampling at the collector for cost control (see link above).
4. **Retention** — Configure Prometheus `--storage.tsdb.retention.time` and Loki `limits_config.retention_period`.
5. **Secrets** — Use Docker secrets or a vault instead of plain `.env` for production credentials.
6. **Resource attributes** — Add `k8s.pod.name`, `k8s.namespace.name`, etc. if running in Kubernetes.
7. **Batch size** — Tune `send_batch_size` and `timeout` in `otel-collector-config.yaml` under load.
8. **Grafana** — Disable anonymous access (`GF_AUTH_ANONYMOUS_ENABLED=false`) in production.

---

## Makefile Targets

```
make up           Start the stack (otel-starter up)
make down         Stop the stack
make status       Check service health
make demo         Send 20 demo requests
make install      pip install -e ".[dev]"
make run-api      Run API locally with reload
make ui-install   npm install in ui/
make ui-dev       Start Vue dev server
make lint         ruff check src/
make test         pytest tests/ -v
make logs         Follow logs from api and otel-collector
make jaeger       Open Jaeger UI in browser
make grafana      Open Grafana in browser
```

---

## Contributing

1. Fork and create a feature branch
2. Install dev dependencies: `pip install -e ".[dev]"`
3. Make your changes and add tests
4. Run `ruff check src/` and `pytest tests/`
5. Open a pull request with a clear description

---

## License

MIT — see LICENSE file for details.
