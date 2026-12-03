from __future__ import annotations

from dataclasses import dataclass

import httpx
import pytest
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from otel_starter.api.app import create_app
from otel_starter.config import Settings
from otel_starter.inprocess import InProcessClient
from otel_starter.telemetry import setup_telemetry


@dataclass
class Harness:
    client: InProcessClient
    spans: InMemorySpanExporter
    reader: InMemoryMetricReader
    logs: InMemoryLogRecordExporter

    def finished(self) -> list[ReadableSpan]:
        return list(self.spans.get_finished_spans())

    def span(self, name: str) -> ReadableSpan:
        matches = [s for s in self.finished() if s.name == name]
        assert len(matches) == 1, f"expected one {name!r} span, got {[s.name for s in self.finished()]}"
        return matches[0]

    def metric_points(self, name: str) -> list:
        """All data points of one metric instrument, as exported by the SDK."""
        data = self.reader.get_metrics_data()
        points = []
        for rm in data.resource_metrics if data else []:
            for sm in rm.scope_metrics:
                for metric in sm.metrics:
                    if metric.name == name:
                        points.extend(metric.data.data_points)
        return points

    def counter_by(self, name: str, attribute: str) -> dict:
        return {p.attributes[attribute]: p.value for p in self.metric_points(name)}


def make_harness(settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None) -> Harness:
    settings = settings or Settings(_env_file=None)
    spans, reader, logs = InMemorySpanExporter(), InMemoryMetricReader(), InMemoryLogRecordExporter()
    telemetry = setup_telemetry(settings, span_exporter=spans, metric_reader=reader, log_exporter=logs)
    app = create_app(settings, telemetry, upstream_transport=transport)
    return Harness(InProcessClient(app), spans, reader, logs)


@pytest.fixture
def shop():
    harness = make_harness()
    yield harness
    harness.client.close()


def order(customer: str, token: str = "tok_visa", **lines: int) -> dict:
    """order("cus_x", BB_GRND_01=1) -> request body; SKU dashes written as underscores."""
    return {
        "customer_id": customer,
        "payment_token": token,
        "lines": [{"sku": sku.replace("_", "-"), "quantity": qty} for sku, qty in lines.items()],
    }
