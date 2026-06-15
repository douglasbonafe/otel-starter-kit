from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_name: str = "otel-starter-demo"
    app_version: str = "0.1.0"
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    # OTLP Exporter
    otlp_endpoint: str = "http://localhost:4317"
    otlp_insecure: bool = True

    # Jaeger (for UI queries)
    jaeger_ui_url: str = "http://localhost:16686"
    jaeger_api_url: str = "http://localhost:16686"

    # Prometheus
    prometheus_url: str = "http://localhost:9090"

    # Loki
    loki_url: str = "http://localhost:3100"

    # Grafana
    grafana_url: str = "http://localhost:3000"

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Sampling rate (0.0 to 1.0)
    trace_sample_rate: float = 1.0

settings = Settings()
