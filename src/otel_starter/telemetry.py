"""
Core OpenTelemetry setup: Traces, Metrics, Logs.
Call setup_telemetry() once at app startup.
"""
import logging
from typing import Optional

from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased, ALWAYS_ON
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader, ConsoleMetricExporter
from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION
from opentelemetry._logs import set_logger_provider
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor, ConsoleLogExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor

from .config import settings

_tracer_provider: Optional[TracerProvider] = None
_meter_provider: Optional[MeterProvider] = None
_logger_provider: Optional[LoggerProvider] = None


def _build_resource() -> Resource:
    return Resource.create({
        SERVICE_NAME: settings.app_name,
        SERVICE_VERSION: settings.app_version,
        "deployment.environment": settings.app_env,
    })


def setup_telemetry(app=None, use_console: bool = False) -> None:
    """
    Initialize OpenTelemetry providers.

    Args:
        app: FastAPI application instance (for auto-instrumentation).
        use_console: If True, also export to stdout (useful for debugging).
    """
    global _tracer_provider, _meter_provider, _logger_provider

    resource = _build_resource()

    # ── Traces ────────────────────────────────────────────────────────────
    sampler = (
        ALWAYS_ON
        if settings.trace_sample_rate >= 1.0
        else TraceIdRatioBased(settings.trace_sample_rate)
    )
    _tracer_provider = TracerProvider(resource=resource, sampler=sampler)

    otlp_span_exporter = OTLPSpanExporter(
        endpoint=settings.otlp_endpoint,
        insecure=settings.otlp_insecure,
    )
    _tracer_provider.add_span_processor(BatchSpanProcessor(otlp_span_exporter))
    if use_console:
        _tracer_provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(_tracer_provider)

    # ── Metrics ───────────────────────────────────────────────────────────
    otlp_metric_exporter = OTLPMetricExporter(
        endpoint=settings.otlp_endpoint,
        insecure=settings.otlp_insecure,
    )
    readers = [PeriodicExportingMetricReader(otlp_metric_exporter, export_interval_millis=10_000)]
    if use_console:
        readers.append(PeriodicExportingMetricReader(ConsoleMetricExporter()))

    _meter_provider = MeterProvider(resource=resource, metric_readers=readers)
    metrics.set_meter_provider(_meter_provider)

    # ── Logs ──────────────────────────────────────────────────────────────
    otlp_log_exporter = OTLPLogExporter(
        endpoint=settings.otlp_endpoint,
        insecure=settings.otlp_insecure,
    )
    _logger_provider = LoggerProvider(resource=resource)
    _logger_provider.add_log_record_processor(BatchLogRecordProcessor(otlp_log_exporter))
    if use_console:
        _logger_provider.add_log_record_processor(BatchLogRecordProcessor(ConsoleLogExporter()))

    set_logger_provider(_logger_provider)

    # Attach OTEL to Python's standard logging
    LoggingInstrumentor().instrument(set_logging_format=True)
    handler = LoggingHandler(level=logging.NOTSET, logger_provider=_logger_provider)
    logging.getLogger().addHandler(handler)

    # ── Auto-instrument libraries ─────────────────────────────────────────
    RequestsInstrumentor().instrument()
    if app is not None:
        FastAPIInstrumentor.instrument_app(app)


def get_tracer(name: str = __name__):
    return trace.get_tracer(name)


def get_meter(name: str = __name__):
    return metrics.get_meter(name)


def shutdown_telemetry() -> None:
    if _tracer_provider:
        _tracer_provider.shutdown()
    if _meter_provider:
        _meter_provider.shutdown()
    if _logger_provider:
        _logger_provider.shutdown()
