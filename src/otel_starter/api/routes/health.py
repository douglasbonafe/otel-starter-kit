import logging
from fastapi import APIRouter
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    version: str
    service: str


@router.get("/", response_model=HealthResponse)
async def health_check():
    logger.info("Health check called")
    from ...config import settings
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        service=settings.app_name,
    )
