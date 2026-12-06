"""Health check endpoints."""

from typing import Any

import redis.asyncio as redis
import structlog
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.db.session import async_session_maker
from app.schemas import HealthResponse, ReadinessResponse

router = APIRouter()
logger = structlog.get_logger()


async def get_redis_client() -> Any:
    """Get Redis client for health checks."""

    from app.core.config import settings

    return redis.from_url(str(settings.REDIS_URL))


async def get_db_session() -> Any:
    """Get database session for health checks."""
    from app.db.session import async_session_maker

    async with async_session_maker() as session:
        yield session


__all__ = ["get_db_session", "get_redis_client", "router"]


@router.get("/live", response_model=HealthResponse)
async def health_live() -> HealthResponse:
    """
    Liveness probe endpoint.
    Returns 200 if the application is running.
    """
    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadinessResponse)
async def health_ready(
    redis_client: redis.Redis = Depends(get_redis_client),
) -> Any:
    """
    Readiness probe endpoint.
    Returns 200 if the application is ready to serve traffic (DB + Redis).
    Returns 503 if either DB or Redis is unavailable.
    """
    db_status = "ok"
    redis_status = "ok"

    # Check database
    try:
        async with async_session_maker() as session:
            await session.execute(text("SELECT 1"))
    except Exception as e:  # noqa: BLE001 - health probe must report any failure as "error"
        logger.error("Database health check failed", error=str(e))
        db_status = "error"

    # Check Redis
    try:
        await redis_client.ping()
    except Exception as e:  # noqa: BLE001 - health probe must report any failure as "error"
        logger.error("Redis health check failed", error=str(e))
        redis_status = "error"

    status_str = "ok" if db_status == "ok" and redis_status == "ok" else "degraded"

    response = ReadinessResponse(
        status=status_str,
        database=db_status,
        redis=redis_status,
    )

    if status_str == "degraded":
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=response.model_dump(),
        )

    return response
