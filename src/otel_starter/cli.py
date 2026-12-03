"""otel-starter: run the observability stack, send traffic, inspect telemetry."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import httpx
import typer
from rich.console import Console
from rich.table import Table
from rich.tree import Tree

from .scenario import MORNING_RUSH

app = typer.Typer(name="otel-starter", help=__doc__, add_completion=False, no_args_is_help=True)
console = Console()
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _compose(*args: str) -> int:
    compose_file = PROJECT_ROOT / "docker-compose.yml"
    if not compose_file.exists():
        console.print(f"[red]{compose_file} not found; run from a source checkout.[/red]")
        raise typer.Exit(1)
    return subprocess.run(["docker", "compose", "-f", str(compose_file), *args], cwd=PROJECT_ROOT).returncode


@app.command()
def up(build: bool = typer.Option(False, "--build", help="Rebuild the API image")) -> None:
    """Start collector, Jaeger, Prometheus, Loki, Grafana and the API (Docker Compose)."""
    code = _compose("up", "-d", *(["--build"] if build else []))
    if code:
        raise typer.Exit(code)
    console.print(
        "API http://localhost:8000/docs · Jaeger http://localhost:16686 · "
        "Prometheus http://localhost:9090 · Grafana http://localhost:3000"
    )


@app.command()
def down(volumes: bool = typer.Option(False, "--volumes", "-v", help="Also remove volumes")) -> None:
    """Stop the stack."""
    raise typer.Exit(_compose("down", *(["-v"] if volumes else [])))


@app.command()
def status(api_url: str = typer.Option("http://localhost:8000", envvar="API_URL")) -> None:
    """Show which backends the API can reach."""
    try:
        data = httpx.get(f"{api_url}/api/telemetry/status", timeout=10).json()
    except httpx.HTTPError as exc:
        console.print(f"[red]Cannot reach the API at {api_url}: {exc}[/red]")
        raise typer.Exit(1) from exc
    table = Table("Backend", "State")
    for name, state in data.items():
        table.add_row(name, state)
    console.print(table)


@app.command()
def demo(api_url: str = typer.Option("http://localhost:8000", envvar="API_URL")) -> None:
    """Replay the morning-rush scenario against a running API."""
    with httpx.Client(base_url=api_url, timeout=10) as client:
        failures = _replay(client)
    console.print("Traces: http://localhost:16686/search?service=otel-starter-demo")
    if failures:
        raise typer.Exit(1)


@app.command()
def simulate() -> None:
    """Run the scenario in-process with in-memory exporters and print the telemetry. No Docker needed."""
    from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    from .api.app import create_app
    from .config import Settings
    from .inprocess import InProcessClient
    from .telemetry import setup_telemetry

    spans, reader, logs = InMemorySpanExporter(), InMemoryMetricReader(), InMemoryLogRecordExporter()
    telemetry = setup_telemetry(Settings(), span_exporter=spans, metric_reader=reader, log_exporter=logs)
    with InProcessClient(create_app(Settings(), telemetry)) as client:
        failures = _replay(client)
        _print_traces(spans.get_finished_spans())
        _print_metrics(reader)
        console.print(
            f"\n[bold]Log records[/bold]: {len(logs.get_finished_logs())}, each carrying the trace_id of its request"
        )
    if failures:
        raise typer.Exit(1)


def _replay(client) -> int:
    table = Table("Step", "HTTP", "Expected", "Result")
    failures = 0
    for step in MORNING_RUSH:
        resp = client.post("/orders", json=step.payload)
        ok = resp.status_code == step.expected_status
        failures += not ok
        body = resp.json()
        result = body.get("order_id") or body.get("detail")
        table.add_row(
            step.description,
            str(resp.status_code),
            str(step.expected_status),
            f"{'' if ok else '[red]UNEXPECTED[/red] '}{result}",
        )
    console.print(table)
    return failures


def _print_traces(spans) -> None:
    by_id = {s.context.span_id: s for s in spans}
    children: dict[int, list] = {}
    roots = []
    for s in sorted(spans, key=lambda s: s.start_time):
        if s.parent is not None and s.parent.span_id in by_id:
            children.setdefault(s.parent.span_id, []).append(s)
        else:
            roots.append(s)

    def label(s) -> str:
        keep = {k: v for k, v in s.attributes.items() if k.startswith("shop.") or k == "http.route"}
        status = " [red]ERROR[/red]" if s.status.status_code.name == "ERROR" else ""
        return f"{s.name}{status} [dim]{json.dumps(keep, default=str)}[/dim]"

    def add(node, s) -> None:
        branch = node.add(label(s))
        for child in children.get(s.context.span_id, []):
            add(branch, child)

    console.print(f"\n[bold]Traces[/bold] ({len(roots)})")
    for root in roots:
        tree = Tree(f"trace {root.context.trace_id:032x}")
        add(tree, root)
        console.print(tree)


def _print_metrics(reader) -> None:
    table = Table("Metric", "Attributes", "Value")
    for rm in reader.get_metrics_data().resource_metrics:
        for sm in rm.scope_metrics:
            for metric in sm.metrics:
                if not metric.name.startswith("shop."):
                    continue
                for point in metric.data.data_points:
                    value = getattr(point, "value", None)
                    if value is None:  # histogram
                        value = f"count={point.count} sum={point.sum:.2f}"
                    table.add_row(metric.name, json.dumps(dict(point.attributes)), str(value))
    console.print("\n[bold]Metrics[/bold]")
    console.print(table)


@app.command()
def trace(
    operation: str = typer.Argument("cli-test-span"),
    service: str = typer.Option("otel-starter-cli", "--service", "-s"),
    otlp: str = typer.Option("http://localhost:4317", envvar="OTLP_ENDPOINT"),
) -> None:
    """Send one test span straight to the collector."""
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import SERVICE_NAME, Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor

    provider = TracerProvider(resource=Resource.create({SERVICE_NAME: service}))
    provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint=otlp, insecure=True)))
    with provider.get_tracer("otel_starter.cli").start_as_current_span(operation) as span:
        span.set_attribute("cli.generated", True)
        time.sleep(0.05)
    provider.shutdown()
    console.print(f"Span '{operation}' sent for service '{service}' to {otlp}")


@app.command()
def logs(
    api_url: str = typer.Option("http://localhost:8000", envvar="API_URL"),
    limit: int = typer.Option(20, "--limit", "-n"),
) -> None:
    """Print recent log lines from Loki (through the API proxy)."""
    try:
        data = httpx.get(f"{api_url}/api/telemetry/logs", params={"limit": limit}, timeout=10).json()
    except httpx.HTTPError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    lines = [(ts, line) for stream in data.get("data", {}).get("result", []) for ts, line in stream.get("values", [])]
    if not lines:
        console.print("No logs found.")
    for ts, line in sorted(lines):
        console.print(f"[dim]{ts}[/dim] {line}")


if __name__ == "__main__":
    app()
