import uvicorn
from .config import settings

if __name__ == "__main__":
    uvicorn.run(
        "otel_starter.api.app:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
