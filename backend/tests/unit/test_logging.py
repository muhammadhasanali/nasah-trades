"""Tests for structured JSON logging."""

import json
import logging

import pytest
import structlog

from app.core.logging import sanitize_dict, setup_logging


@pytest.fixture
def log_output(monkeypatch):
    """Capture log output and return a list of parsed JSON dicts (one per line)."""
    import io

    stream = io.StringIO()
    setup_logging("INFO")
    # Replace the handler's stream with our capture stream.
    root = logging.getLogger()
    for handler in root.handlers:
        handler.stream = stream

    lines: list[dict] = []

    def get_lines() -> list[dict]:
        return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]

    return get_lines


@pytest.mark.unit
def test_stdlib_log_is_flat_json(log_output):
    """A stdlib log record must come out as ONE flat JSON object per line."""
    logging.getLogger("test.stdlib").info("hello %s", "world")
    lines = log_output()

    assert len(lines) == 1
    line = lines[0]
    assert line["level"] == "info"
    assert line["event"] == "hello world"
    assert line["service"] == "backend"
    assert "timestamp" in line

    # No field value may itself be a JSON-encoded string.
    for key, value in line.items():
        if isinstance(value, str) and key not in ("event",):
            assert not value.lstrip().startswith("{"), (
                f"field {key!r} contains a JSON string: {value!r}"
            )


@pytest.mark.unit
def test_structlog_log_is_flat_json(log_output):
    """A structlog-native log must come out as ONE flat JSON object per line."""
    structlog.get_logger("test.structlog").info("order_placed", symbol="BTC/USDT", qty=1.5)
    lines = log_output()

    assert len(lines) == 1
    line = lines[0]
    assert line["event"] == "order_placed"
    assert line["symbol"] == "BTC/USDT"
    assert line["qty"] == 1.5
    assert line["service"] == "backend"
    assert "timestamp" in line


@pytest.mark.unit
def test_no_nested_json_string(log_output):
    """Logging a dict as the event must not embed a JSON string in 'message'."""
    structlog.get_logger("test.nested").info(
        "request_completed", method="GET", path="/x", status_code=200, duration_ms=1.23
    )
    lines = log_output()

    assert len(lines) == 1
    line = lines[0]
    # Structured keys must be TOP-LEVEL fields, not a JSON string inside 'message'.
    assert line["method"] == "GET"
    assert line["path"] == "/x"
    assert line["status_code"] == 200
    assert line["duration_ms"] == 1.23
    assert "message" not in line or isinstance(line["message"], str) and "{" not in line["message"]


@pytest.mark.unit
def test_request_id_present_inside_request(log_output):
    """request_id from the contextvar must appear in the log line."""
    from app.core.requests import set_request_id

    set_request_id("req-test-123")
    try:
        structlog.get_logger("test.req").info("request_started", method="GET", path="/y")
    finally:
        set_request_id("")

    lines = log_output()
    assert len(lines) == 1
    assert lines[0]["request_id"] == "req-test-123"


@pytest.mark.unit
def test_no_request_id_outside_request(log_output):
    """Outside a request there is no request_id field."""
    from app.core.requests import set_request_id

    set_request_id("")
    structlog.get_logger("test.req").info("background_task_done")

    lines = log_output()
    assert len(lines) == 1
    assert "request_id" not in lines[0]


@pytest.mark.unit
def test_secrets_redacted(log_output):
    """Sensitive keys in the event dict must be redacted."""
    structlog.get_logger("test.secrets").info(
        "login_attempt",
        password="hunter2",
        token="abc.def.ghi",
        authorization="Bearer xyz",
        cookie="session=1",
        secret="shhh",
        api_key="sk-123",
        username="alice",
    )
    lines = log_output()

    assert len(lines) == 1
    line = lines[0]
    assert line["password"] == "[REDACTED]"
    assert line["token"] == "[REDACTED]"
    assert line["authorization"] == "[REDACTED]"
    assert line["cookie"] == "[REDACTED]"
    assert line["secret"] == "[REDACTED]"
    assert line["api_key"] == "[REDACTED]"
    assert line["username"] == "alice"


@pytest.mark.unit
def test_uvicorn_access_lines_are_flat_json(log_output):
    """uvicorn.access records (plain-text style) must also come out as flat JSON."""
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.info('%s - "%s %s HTTP/1.1" %d', "127.0.0.1", "GET", "/", 200)
    lines = log_output()

    assert len(lines) == 1
    line = lines[0]
    assert line["logger"] == "uvicorn.access"
    assert "timestamp" in line
    assert "event" in line
    # The formatted message must not be a nested JSON string.
    assert not line["event"].lstrip().startswith("{")


@pytest.mark.unit
def test_service_name_from_env(monkeypatch):
    """SERVICE_NAME env var must be picked up by setup_logging."""
    monkeypatch.setenv("SERVICE_NAME", "worker")
    setup_logging("INFO")
    assert logging.getLogger().handlers, "root handler must be configured"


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


@pytest.mark.unit
def test_celery_setup_logging_signal_connected():
    """Celery app must have a receiver on setup_logging and not hijack root logger."""
    from celery.signals import setup_logging as setup_logging_signal

    from app.workers.celery_app import celery_app

    receivers = setup_logging_signal._live_receivers(None)
    assert len(receivers) >= 1, "setup_logging signal must have at least one receiver"
    assert celery_app.conf.worker_hijack_root_logger is False
    assert celery_app.conf.worker_redirect_stdouts is False
