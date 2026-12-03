"""
OpenTelemetry wiring: one TracerProvider, MeterProvider and LoggerProvider
per application instance.

Production uses OTLP/gRPC exporters pointed at the collector. Tests and the
`otel-starter simulate` command pass in-memory exporters instead, which is
why the exporters are parameters rather than hard-coded.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import (
    BatchLogRecordProcessor,
    LogRecordExporter,
    SimpleLogRecordProcessor,
)
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import MetricReader, PeriodicExportingMetricReader
from opentelemetry.sdk.resources import SERVICE_NAME, SERVICE_VERSION, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased

from .config import Settings

INSTRUMENTATION_SCOPE = "otel_starter"
APP_LOGGER = "otel_starter"


def build_resource(settings: Settings) -> Resource:
    return Resource.create(
        {
            SERVICE_NAME: settings.app_name,
            SERVICE_VERSION: settings.app_version,
            "deployment.environment.name": settings.app_env,
        }
    )


def build_sampler(rate: float) -> ParentBased:
    if not 0.0 <= rate <= 1.0:
        raise ValueError(f"trace_sample_rate must be between 0 and 1, got {rate}")
    return ParentBased(root=TraceIdRatioBased(rate))


@dataclass
class Telemetry:
    tracer_provider: TracerProvider
    meter_provider: MeterProvider
    logger_provider: LoggerProvider
    _log_handler: logging.Handler = field(repr=False)

    def tracer(self) -> trace.Tracer:
        return self.tracer_provider.get_tracer(INSTRUMENTATION_SCOPE)

    def meter(self) -> metrics.Meter:
        return self.meter_provider.get_meter(INSTRUMENTATION_SCOPE)

    def shutdown(self) -> None:
        logging.getLogger(APP_LOGGER).removeHandler(self._log_handler)
        self.tracer_provider.shutdown()
        self.meter_provider.shutdown()
        self.logger_provider.shutdown()


def setup_telemetry(
    settings: Settings,
    *,
    span_exporter: SpanExporter | None = None,
    metric_reader: MetricReader | None = None,
    log_exporter: LogRecordExporter | None = None,
    set_global: bool = False,
) -> Telemetry:
    """
    Build the three providers. Exporters that are not passed in default to
    OTLP/gRPC at ``settings.otlp_endpoint`` with batching; exporters that are
    passed in are flushed synchronously so tests can read them immediately.
    """
    resource = build_resource(settings)

    tracer_provider = TracerProvider(resource=resource, sampler=build_sampler(settings.trace_sample_rate))
    if span_exporter is None:
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

        tracer_provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otlp_endpoint, insecure=settings.otlp_insecure))
        )
    else:
        tracer_provider.add_span_processor(SimpleSpanProcessor(span_exporter))

    if metric_reader is None:
        from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter

        metric_reader = PeriodicExportingMetricReader(
            OTLPMetricExporter(endpoint=settings.otlp_endpoint, insecure=settings.otlp_insecure),
            export_interval_millis=settings.metric_export_interval_ms,
        )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])

    logger_provider = LoggerProvider(resource=resource)
    if log_exporter is None:
        from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter

        logger_provider.add_log_record_processor(
            BatchLogRecordProcessor(OTLPLogExporter(endpoint=settings.otlp_endpoint, insecure=settings.otlp_insecure))
        )
    else:
        logger_provider.add_log_record_processor(SimpleLogRecordProcessor(log_exporter))

    # Records logged through the "otel_starter" logger become OTLP log
    # records; the handler stamps them with the active trace and span id.
    handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
    app_logger = logging.getLogger(APP_LOGGER)
    app_logger.setLevel(logging.INFO)
    app_logger.addHandler(handler)

    if set_global:
        trace.set_tracer_provider(tracer_provider)
        metrics.set_meter_provider(meter_provider)
        set_logger_provider(logger_provider)

    return Telemetry(tracer_provider, meter_provider, logger_provider, handler)
