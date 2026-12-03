"""Pydantic schemas package."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check response."""

    status: str


class ReadinessResponse(BaseModel):
    """Readiness check response."""

    status: str
    database: str | None = None
    redis: str | None = None


__all__ = ["HealthResponse", "ReadinessResponse"]