from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Service identity (becomes OpenTelemetry resource attributes)
    app_name: str = "otel-starter-demo"
    app_version: str = "0.2.0"
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000

    # OTLP gRPC endpoint of the collector
    otlp_endpoint: str = "http://localhost:4317"
    otlp_insecure: bool = True
    metric_export_interval_ms: int = 10_000

    # Fraction of new traces to sample (child spans follow their parent).
    trace_sample_rate: float = 1.0

    # Backends queried by the UI proxy
    jaeger_api_url: str = "http://localhost:16686"
    prometheus_url: str = "http://localhost:9090"
    loki_url: str = "http://localhost:3100"
    grafana_url: str = "http://localhost:3000"

    cors_origins: list[str] = ["http://localhost:5173"]
