"""Tests for standardized error handling."""
import json
import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import (
    AppError,
    app_error_handler,
    validation_exception_handler,
    not_found_error_handler,
)

@pytest.mark.asyncio
async def test_app_error_handler():
    """Test standard AppError handler."""
    exc = AppError("Test error", "test_code", {"key": "val"}, 400)
    # Mock request
    class MockRequest:
        def __init__(self) -> None:
            self.state = type("State", (), {"request_id": "test-req-id"})()

    response = await app_error_handler(MockRequest(), exc)
    assert response.status_code == 400
    assert response.headers["X-Request-ID"] == "test-req-id"
    data = json.loads(response.body)
    assert data["error"]["code"] == "test_code"
    assert data["error"]["request_id"] == "test-req-id"

@pytest.mark.asyncio
async def test_validation_exception_handler():
    """Test Pydantic validation error handler."""
    # Create a dummy validation error
    errors = [{"loc": ("body", "field1"), "msg": "field required", "type": "value_error.missing"}]
    exc = RequestValidationError(errors)

    # Mock request
    class MockRequest:
        state = type("State", (), {"request_id": "test-req-id"})()

    response = await validation_exception_handler(MockRequest(), exc)
    assert response.status_code == 422
    data = json.loads(response.body)
    assert data["error"]["code"] == "validation_error"

@pytest.mark.asyncio
async def test_not_found_error_handler():
    """Test 404 handler."""
    exc = StarletteHTTPException(status_code=404)

    # Mock request
    class MockRequest:
        url = type("URL", (), {"path": "/unknown"})()
        state = type("State", (), {"request_id": "test-req-id"})()

    response = await not_found_error_handler(MockRequest(), exc)
    data = json.loads(response.body)
    assert data["error"]["code"] == "not_found"
