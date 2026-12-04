"""Tests for Celery application configuration."""

import pytest

from app.workers.celery_app import celery_app, ping


@pytest.mark.unit
def test_celery_app_config():
    """Test Celery app is configured correctly."""
    assert celery_app.main == "nasah_trades"
    assert celery_app.conf.task_serializer == "json"
    assert celery_app.conf.result_serializer == "json"
    assert "json" in celery_app.conf.accept_content
    assert celery_app.conf.timezone == "UTC"
    assert celery_app.conf.enable_utc is True
    assert celery_app.conf.task_acks_late is True


@pytest.mark.unit
def test_ping_task_registered():
    """Test the ping task is registered with the Celery app."""
    assert "ping" in celery_app.tasks


@pytest.mark.unit
def test_ping_task_execution():
    """Test ping task returns pong when executed directly."""
    result = ping()
    assert result == "pong"
