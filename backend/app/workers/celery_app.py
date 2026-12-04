"""Celery application configuration and initialization."""

import os
from celery import Celery
from pydantic_settings import BaseSettings

class CelerySettings(BaseSettings):
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

settings = CelerySettings()

celery_app = Celery(
    "nasah_trades",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    beat_schedule={},
)

@celery_app.task(name="ping")
def ping() -> str:
    """Simple ping task for health checks."""
    return "pong"
