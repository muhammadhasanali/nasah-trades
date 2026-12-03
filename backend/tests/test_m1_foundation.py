"""Tests for Milestone M1: Foundation."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    hash_password,
    verify_password,
    check_password_strength,
    create_access_token,
    decode_token,
)
from app.main import app


@pytest.fixture
def client():
    """Test client for FastAPI app."""
    return TestClient(app)


def test_health_live(client):
    """Test liveness health endpoint."""
    response = client.get("/health/live")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_root_endpoint(client):
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "Nasah Trades" in data["message"]


def test_password_hashing():
    """Test password hashing and verification."""
    password = "SecurePassword123!"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword123!", hashed) is False


def test_password_strength():
    """Test password strength validation."""
    # Too short
    valid, err = check_password_strength("short123")
    assert valid is False
    assert err is not None

    # Common password
    valid, err = check_password_strength("password123")
    assert valid is False
    assert err is not None

    # Strong password
    valid, err = check_password_strength("ValidSecurePassword123!")
    assert valid is True
    assert err is None


def test_jwt_tokens():
    """Test JWT token creation and decoding."""
    from datetime import timedelta

    data = {"sub": "user_id_123", "role": "user"}
    # Use a long expiration to avoid token expiry during test execution
    token = create_access_token(data, expires_delta=timedelta(hours=1))

    assert isinstance(token, str)

    decoded = decode_token(token)
    assert decoded["sub"] == "user_id_123"
    assert decoded["role"] == "user"
    assert decoded["type"] == "access"


def test_config_validation_fail_fast():
    """Test that config fails if SECRET_KEY is default."""
    import os

    # Save original env
    orig_key = os.environ.get("SECRET_KEY")

    try:
        os.environ["SECRET_KEY"] = "change_me_min_32_chars_random"
        # Should raise validation error when initialized
        with pytest.raises(Exception):
            Settings(_env_file=None)
    finally:
        if orig_key:
            os.environ["SECRET_KEY"] = orig_key
        else:
            os.environ.pop("SECRET_KEY", None)
