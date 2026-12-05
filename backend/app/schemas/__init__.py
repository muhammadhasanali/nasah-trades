"""Pydantic schemas package."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"


class ReadinessResponse(BaseModel):
    """Readiness check response."""

    status: str = "ok"
    database: str = "ok"
    redis: str = "ok"


__all__ = ["HealthResponse", "ReadinessResponse"]
