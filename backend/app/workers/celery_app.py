"""Celery application configuration and initialization."""

import os

from celery import Celery
from celery.signals import setup_logging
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
    # Keep Celery from taking over logging; we route it through structlog.
    worker_hijack_root_logger=False,
    worker_redirect_stdouts=False,
)


@setup_logging.connect
def configure_logging(**_kwargs: object) -> None:
    """Use the same flat-JSON logging setup as the backend.

    Because a receiver is connected to this signal, Celery will not
    configure logging itself.
    """
    from app.core.logging import setup_logging

    setup_logging()


@celery_app.task(name="ping")
def ping() -> str:
    """Simple ping task for health checks."""
    return "pong"
