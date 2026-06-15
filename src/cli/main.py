"""
otel-starter CLI — manage and test your OpenTelemetry stack.
"""
import os
import sys
import time
import json
import subprocess
from pathlib import Path
from typing import Optional

import typer
import httpx
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource, SERVICE_NAME
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter

app = typer.Typer(
    name="otel-starter",
    help="OpenTelemetry Starter Kit — manage observability for your stack.",
    add_completion=False,
)
console = Console()

PROJECT_ROOT = Path(__file__).parent.parent.parent
DEFAULT_OTLP = os.getenv("OTLP_ENDPOINT", "http://localhost:4317")
DEFAULT_API  = os.getenv("API_URL", "http://localhost:8000")


def _get_docker_compose_path() -> Path:
    p = PROJECT_ROOT / "docker-compose.yml"
    if not p.exists():
        typer.echo("docker-compose.yml not found. Are you in the project root?", err=True)
        raise typer.Exit(1)
    return p


def _init_tracer(service: str, otlp_endpoint: str) -> trace.Tracer:
    resource = Resource.create({SERVICE_NAME: service})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True))
    )
    trace.set_tracer_provider(provider)
    return trace.get_tracer(service)


def _init_meter(service: str, otlp_endpoint: str) -> metrics.Meter:
    resource = Resource.create({SERVICE_NAME: service})
    exporter = OTLPMetricExporter(endpoint=otlp_endpoint, insecure=True)
    reader = PeriodicExportingMetricReader(exporter, export_interval_millis=1000)
    provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)
    return metrics.get_meter(service)


# ── Commands ──────────────────────────────────────────────────────────────────

@app.command()
def init(
    env_file: Path = typer.Option(PROJECT_ROOT / ".env", help="Output .env file path"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing .env"),
):
    """Generate a .env file from the template."""
    example = PROJECT_ROOT / ".env.example"
    if not example.exists():
        typer.echo("❌  .env.example not found", err=True)
        raise typer.Exit(1)
    if env_file.exists() and not force:
        typer.echo(f"⚠️  {env_file} already exists. Use --force to overwrite.")
        raise typer.Exit(0)
    env_file.write_text(example.read_text())
    console.print(f"[green]✔[/green] Created [bold]{env_file}[/bold]")
    console.print("Edit it to match your environment, then run [bold]otel-starter up[/bold].")


@app.command()
def up(
    detach: bool = typer.Option(True, "--detach/--no-detach", "-d", help="Run in background"),
    build: bool = typer.Option(False, "--build", help="Rebuild images"),
):
    """Start the full observability stack via Docker Compose."""
    dc = _get_docker_compose_path()
    cmd = ["docker", "compose", "-f", str(dc), "up"]
    if detach:
        cmd.append("-d")
    if build:
        cmd.append("--build")
    console.print("[bold cyan]Starting stack...[/bold cyan]")
    result = subprocess.run(cmd, cwd=PROJECT_ROOT)
    if result.returncode == 0:
        console.print("[green]✔[/green] Stack is up.")
        console.print("  Jaeger UI   → http://localhost:16686")
        console.print("  Prometheus  → http://localhost:9090")
        console.print("  Grafana     → http://localhost:3000  (admin/admin)")
        console.print("  API         → http://localhost:8000/docs")
        console.print("  UI          → http://localhost:5173")
    else:
        raise typer.Exit(result.returncode)


@app.command()
def down(
    volumes: bool = typer.Option(False, "--volumes", "-v", help="Also remove volumes"),
):
    """Stop the observability stack."""
    dc = _get_docker_compose_path()
    cmd = ["docker", "compose", "-f", str(dc), "down"]
    if volumes:
        cmd.append("-v")
    subprocess.run(cmd, cwd=PROJECT_ROOT)


@app.command()
def status(
    api_url: str = typer.Option(DEFAULT_API, envvar="API_URL"),
):
    """Check the health of all stack services."""
    console.print("[bold cyan]Checking stack status...[/bold cyan]\n")
    try:
        r = httpx.get(f"{api_url}/api/telemetry/status", timeout=5)
        data = r.json()
    except Exception as exc:
        console.print(f"[red]Cannot reach API at {api_url}: {exc}[/red]")
        console.print("Run [bold]otel-starter up[/bold] first.")
        raise typer.Exit(1)

    table = Table(title="Service Status")
    table.add_column("Service", style="bold")
    table.add_column("Status")
    for svc, st in data.items():
        color = "green" if st == "up" else ("yellow" if st == "degraded" else "red")
        table.add_row(svc.capitalize(), f"[{color}]{st}[/{color}]")
    console.print(table)


@app.command()
def trace_cmd(
    operation: str = typer.Argument("cli-test-span"),
    service: str = typer.Option("otel-starter-cli", "--service", "-s"),
    otlp: str = typer.Option(DEFAULT_OTLP, envvar="OTLP_ENDPOINT"),
    attrs: Optional[str] = typer.Option(None, "--attrs", help='JSON string of span attributes, e.g. \'{"key":"val"}\''),
):
    """Emit a test trace span directly to the OTLP collector."""
    t = _init_tracer(service, otlp)
    extra = json.loads(attrs) if attrs else {}
    with t.start_as_current_span(operation) as span:
        span.set_attribute("cli.generated", True)
        for k, v in extra.items():
            span.set_attribute(k, str(v))
        span.add_event("cli_test_event", {"source": "otel-starter-cli"})
        time.sleep(0.1)

    # Flush
    trace.get_tracer_provider().shutdown()
    console.print(f"[green]✔[/green] Trace emitted: operation=[bold]{operation}[/bold], service=[bold]{service}[/bold]")
    console.print(f"  Check → http://localhost:16686/search?service={service}")


app.command(name="trace")(trace_cmd)


@app.command()
def metric(
    name: str = typer.Argument("cli.test.counter"),
    value: float = typer.Argument(1.0),
    service: str = typer.Option("otel-starter-cli", "--service", "-s"),
    otlp: str = typer.Option(DEFAULT_OTLP, envvar="OTLP_ENDPOINT"),
    labels: Optional[str] = typer.Option(None, "--labels", help='JSON string of metric labels'),
):
    """Emit a test metric to the OTLP collector."""
    m = _init_meter(service, otlp)
    extra = json.loads(labels) if labels else {}
    counter = m.create_counter(name=name, description="CLI test metric")
    counter.add(int(value), extra)
    time.sleep(1.5)  # Wait for export
    metrics.get_meter_provider().shutdown()
    console.print(f"[green]✔[/green] Metric emitted: [bold]{name}[/bold] += {value}")
    console.print(f"  Check → http://localhost:9090/graph?g0.expr={name.replace('.', '_')}")


@app.command()
def demo(
    api_url: str = typer.Option(DEFAULT_API, envvar="API_URL"),
    runs: int = typer.Option(5, "--runs", "-n", help="Number of demo requests to send"),
):
    """Fire demo requests against the API to generate sample telemetry."""
    import random
    console.print(f"[bold cyan]Sending {runs} demo requests to {api_url}...[/bold cyan]\n")

    with httpx.Client(timeout=10) as client:
        for i in range(runs):
            # Alternate between order creation and slow simulation
            if i % 3 == 0:
                r = client.get(f"{api_url}/demo/simulate/slow?delay_ms={random.randint(100, 800)}")
            elif i % 3 == 1:
                r = client.post(f"{api_url}/demo/order", json={
                    "product_id": f"PROD-{random.randint(1, 10)}",
                    "quantity": random.randint(1, 5),
                    "user_id": f"usr-{random.randint(100, 999)}",
                })
            else:
                r = client.get(f"{api_url}/demo/simulate/load?requests=5")

            status_color = "green" if r.status_code < 400 else "red"
            console.print(f"  [{status_color}]{r.status_code}[/{status_color}] {r.request.method} {r.request.url.path}")

    console.print(f"\n[green]✔[/green] Done. Open Jaeger to explore traces: http://localhost:16686")


@app.command()
def logs(
    api_url: str = typer.Option(DEFAULT_API, envvar="API_URL"),
    limit: int = typer.Option(20, "--limit", "-n"),
):
    """Tail recent logs from Loki via the API proxy."""
    try:
        r = httpx.get(f"{api_url}/api/telemetry/logs?limit={limit}", timeout=10)
        data = r.json()
        streams = data.get("data", {}).get("result", [])
        if not streams:
            console.print("[yellow]No logs found.[/yellow]")
            return
        for stream in streams:
            for ts, line in stream.get("values", []):
                console.print(f"[dim]{ts}[/dim] {line}")
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")


if __name__ == "__main__":
    app()
