"""Tests for Milestone M1: Foundation."""

import pytest
import json
import os
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.security import (
    hash_password,
    verify_password,
    check_password_strength,
    create_access_token,
    decode_token,
)
from app.main import app
from app.api.v1.health import router as health_router, get_redis_client
from app.db.session import async_session_maker


@pytest.fixture
def client():
    """Test client for FastAPI app."""
    return TestClient(app)


@pytest.fixture
def test_engine():
    """Create test engine with NullPool for async test isolation."""
    from app.db import base
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=NullPool,
    )
    base.Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.mark.unit
def test_health_live(client):
    """Test liveness health endpoint at correct prefix."""
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


@pytest.mark.unit
def test_health_live_missing_route(client):
    """Test that /health/live returns 404 (wrong prefix)."""
    response = client.get("/health/live")
    assert response.status_code == 404


@pytest.mark.unit
def test_health_ready_missing_route(client):
    """Test that /health/ready (without /api/v1) returns 404 (wrong prefix)."""
    response = client.get("/health/ready")
    assert response.status_code == 404


@pytest.mark.unit
def test_health_ready_success(client):
    """Test readiness health endpoint with healthy DB and Redis."""
    # Override Redis dependency
    async def mock_get_redis():
        mock = AsyncMock()
        mock.ping = AsyncMock(return_value=True)
        return mock

    app.dependency_overrides[get_redis_client] = mock_get_redis

    try:
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["database"] == "ok"
        assert data["redis"] == "ok"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.unit
def test_health_ready_redis_down(client):
    """Test readiness health endpoint when Redis is unavailable."""
    async def mock_get_redis_down():
        mock = AsyncMock()
        mock.ping = AsyncMock(side_effect=Exception("Redis down"))
        return mock

    app.dependency_overrides[get_redis_client] = mock_get_redis_down

    try:
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "degraded"
        assert data["redis"] == "error"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.unit
def test_health_ready_db_down(client):
    """Test readiness health endpoint when DB is unavailable."""
    # Override Redis to be ok
    async def mock_get_redis():
        mock = AsyncMock()
        mock.ping = AsyncMock(return_value=True)
        return mock
    app.dependency_overrides[get_redis_client] = mock_get_redis

    try:
        # Patch the async_session_maker to fail
        with patch("app.api.v1.health.async_session_maker") as mock_maker:
            mock_maker.return_value.__aenter__.side_effect = Exception("DB down")

            response = client.get("/api/v1/health/ready")
            assert response.status_code == 503
            data = response.json()
            assert data["status"] == "degraded"
            assert data["database"] == "error"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.unit
def test_health_ready_both_down(client):
    """Test readiness health endpoint when both DB and Redis are unavailable."""
    async def mock_get_redis_down():
        mock = AsyncMock()
        mock.ping = AsyncMock(side_effect=Exception("Redis down"))
        return mock
    app.dependency_overrides[get_redis_client] = mock_get_redis_down

    try:
        # Patch the async_session_maker to fail
        with patch("app.api.v1.health.async_session_maker") as mock_maker:
            mock_maker.return_value.__aenter__.side_effect = Exception("DB down")

            response = client.get("/api/v1/health/ready")
            assert response.status_code == 503
            data = response.json()
            assert data["status"] == "degraded"
            assert data["database"] == "error"
            assert data["redis"] == "error"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.unit
def test_root_endpoint(client):
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "Nasah Trades" in data["message"]