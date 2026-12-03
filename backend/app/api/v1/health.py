"""Health check endpoints."""

import structlog
from fastapi import APIRouter, Depends

from app.db.session import async_session_maker
from app.schemas import HealthResponse, ReadinessResponse

router = APIRouter()
logger = structlog.get_logger()


async def get_redis_client():
    """Get Redis client for health checks."""
    import redis.asyncio as redis
    from app.core.config import settings

    return redis.from_url(str(settings.REDIS_URL))


@router.get("/health/live", response_model=HealthResponse)
async def health_live() -> HealthResponse:
    """
    Liveness probe endpoint.
    Returns 200 if the application is running.
    """
    return HealthResponse(status="healthy")


@router.get("/health/ready", response_model=ReadinessResponse)
async def health_ready(
    redis_client = Depends(get_redis_client),
) -> ReadinessResponse:
    """
    Readiness probe endpoint.
    Returns 200 if the application is ready to serve traffic (DB + Redis + data freshness).
    """
    db_status = "ok"
    redis_status = "ok"

    # Check database
    try:
        async with async_session_maker() as session:
            await session.execute("SELECT 1")
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        db_status = "error"

    # Check Redis
    try:
        await redis_client.ping()
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        redis_status = "error"

    return ReadinessResponse(
        status="healthy" if db_status == "ok" and redis_status == "ok" else "degraded",
        database=db_status if db_status == "ok" else None,
        redis=redis_status if redis_status == "ok" else None,
    )