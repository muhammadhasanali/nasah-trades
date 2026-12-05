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


# Rate limiter tests


def make_redis_mock(pipeline_results):
    """redis.asyncio: pipeline() is sync, only execute() is awaited."""
    pipe = MagicMock()
    pipe.execute = AsyncMock(return_value=pipeline_results)
    redis_mock = MagicMock()
    redis_mock.pipeline = MagicMock(return_value=pipe)
    return redis_mock


@pytest.mark.asyncio
async def test_rate_limiter_allowed():
    """Requests within the limit are allowed."""
    from app.core.rate_limit import create_rate_limiter

    limiter = create_rate_limiter(make_redis_mock([None, 0, None, None]))
    is_limited, remaining = await limiter.is_rate_limited(
        "test_key", limit=10, window_seconds=60
    )
    assert is_limited is False


@pytest.mark.asyncio
async def test_rate_limiter_limited():
    """Requests over the limit are blocked."""
    from app.core.rate_limit import create_rate_limiter

    limiter = create_rate_limiter(make_redis_mock([None, 15, None, None]))
    is_limited, remaining = await limiter.is_rate_limited(
        "test_key", limit=10, window_seconds=60
    )
    assert is_limited is True


# Config fail-fast tests
import json

@pytest.mark.unit
def test_settings_missing_secret_key_raises(monkeypatch):
    """Settings must raise ValidationError when SECRET_KEY is missing."""
    monkeypatch.setenv("SECRET_KEY", "")
    from pydantic import ValidationError
    from app.core.config import Settings
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.unit
def test_settings_short_secret_key_raises(monkeypatch):
    """Settings must raise ValidationError when SECRET_KEY is shorter than 32 chars."""
    monkeypatch.setenv("SECRET_KEY", "short")
    from pydantic import ValidationError
    from app.core.config import Settings
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None)
    assert "SECRET_KEY" in str(exc.value)


@pytest.mark.unit
def test_settings_invalid_database_url_raises(monkeypatch):
    """Settings must raise ValidationError when DATABASE_URL is invalid."""
    monkeypatch.setenv("DATABASE_URL", "not-a-valid-url")
    from pydantic import ValidationError
    from app.core.config import Settings
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None)
    assert "DATABASE_URL" in str(exc.value)


@pytest.mark.unit
def test_settings_debug_in_production_raises(monkeypatch):
    """Settings must raise ValidationError when DEBUG=true and ENVIRONMENT=production."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "true")
    from pydantic import ValidationError
    from app.core.config import Settings
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None)
    assert "DEBUG" in str(exc.value) or "environment" in str(exc.value).lower()


# Valid config loads without error
@pytest.mark.unit
def test_settings_valid_config_loads():
    """Settings must load without error when all values are valid."""
    from app.core.config import Settings
    s = Settings(_env_file=None)
    assert s.SECRET_KEY != ""
    assert s.ENVIRONMENT == "development"


# JWT tests
@pytest.mark.unit
def test_create_access_token():
    """Test JWT token creation."""
    from app.core.security import create_access_token

    data = {"sub": "testuser", "type": "access"}
    token = create_access_token(data=data)
    assert token is not None
    assert isinstance(token, str)


@pytest.mark.unit
def test_decode_token():
    """Test JWT token decoding."""
    from app.core.security import create_access_token, decode_token

    data = {"sub": "testuser", "type": "access"}
    token = create_access_token(data=data)
    payload = decode_token(token)
    assert payload["sub"] == "testuser"
    assert payload["type"] == "access"


@pytest.mark.unit
def test_decode_expired_token_raises(monkeypatch):
    """Test JWT token decoding with expired token raises ValueError."""
    from app.core.security import create_access_token, decode_token

    data = {"sub": "testuser", "type": "access"}
    token = create_access_token(data=data, expires_delta=timedelta(seconds=-1))
    from pytest import raises
    with raises(ValueError) as exc:
        decode_token(token)
    assert "expired" in str(exc.value).lower()


@pytest.mark.unit
def test_decode_tampered_token_raises():
    """Test JWT token decoding with tampered token raises ValueError."""
    from app.core.security import create_access_token, decode_token

    data = {"sub": "testuser", "type": "access"}
    token = create_access_token(data=data)
    # Tamper with the token
    tampered = token[:-5] + "XXXXX"
    from pytest import raises
    with raises(ValueError) as exc:
        decode_token(tampered)
    assert "invalid" in str(exc.value).lower() or "secret" in str(exc.value).lower()


@pytest.mark.unit
def test_check_password_strength():
    """Test password strength checking."""
    from app.core.security import check_password_strength

    # Short password
    result, message = check_password_strength("short")
    assert result is False
    assert message is not None

    # Common password
    result, message = check_password_strength("password")
    assert result is False
    assert message is not None

    # Strong password
    result, message = check_password_strength("MyStr0ngP@ssw0rd!")
    assert result is True
    assert message is None


@pytest.mark.unit
def test_verify_password():
    """Test password verification."""
    from app.core.security import hash_password, verify_password

    hashed = hash_password("mypassword")
    assert verify_password("mypassword", hashed) is True
    assert verify_password("wrongpassword", hashed) is False


@pytest.mark.unit
def test_hash_password():
    """Test password hashing."""
    from app.core.security import hash_password

    hashed = hash_password("mypassword")
    assert hashed is not None
    assert isinstance(hashed, str)
    # Hash should be different from input
    assert hashed != "mypassword"
    # Hash should contain $argon2id$
    assert "$argon2id$" in hashed
