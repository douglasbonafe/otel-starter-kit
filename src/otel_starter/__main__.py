import uvicorn

from .config import Settings

if __name__ == "__main__":
    settings = Settings()
    uvicorn.run("otel_starter.api.app:create_app", factory=True, host=settings.host, port=settings.port)
