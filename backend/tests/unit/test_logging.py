"""Tests for structured JSON logging."""

import json
import logging

import pytest

from app.core.logging import JSONFormatter, sanitize_dict, setup_logging


@pytest.mark.unit
def test_json_formatter_produces_valid_json():
    """Test that log output is valid JSON, not a Python dict repr."""
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="test_file.py",
        lineno=42,
        msg="Test message",
        args=(),
        exc_info=None,
    )
    output = formatter.format(record)

    # Must parse as JSON (would fail with Python repr single-quote output)
    parsed = json.loads(output)
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "test_logger"
    assert parsed["message"] == "Test message"
    assert parsed["file"] == "test_file.py"
    assert parsed["line"] == 42
    assert parsed["timestamp"].endswith("Z")


@pytest.mark.unit
def test_json_formatter_includes_request_id():
    """Test that request_id is included in log output when present."""
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="test_file.py",
        lineno=1,
        msg="Test message",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-abc-123"
    output = formatter.format(record)

    parsed = json.loads(output)
    assert parsed["request_id"] == "req-abc-123"


@pytest.mark.unit
def test_sanitize_dict_redacts_sensitive_keys():
    """Test that sensitive keys are redacted at any nesting level."""
    data = {
        "username": "alice",
        "password": "hunter2",
        "nested": {
            "api_key": "sk-123",
            "visible": "data",
        },
        "items": [{"token": "abc"}, {"ok": 1}],
    }
    sanitized = sanitize_dict(data)

    assert sanitized["username"] == "alice"
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["nested"]["api_key"] == "[REDACTED]"
    assert sanitized["nested"]["visible"] == "data"
    assert sanitized["items"][0]["token"] == "[REDACTED]"
    assert sanitized["items"][1]["ok"] == 1


@pytest.mark.unit
def test_setup_logging_runs():
    """Test that setup_logging configures handlers without errors."""
    setup_logging("INFO")
    root = logging.getLogger()
    assert len(root.handlers) >= 1
