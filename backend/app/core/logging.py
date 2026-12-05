"""Structured JSON logging configuration.

All log lines (backend, worker, beat; uvicorn, sqlalchemy, celery) come out as
ONE flat JSON object per line via structlog's JSONRenderer used as the single
formatter for stdlib logging.
"""

import logging
import sys
from datetime import UTC
from typing import Any

import structlog

# Keys whose values must never appear in logs.
SENSITIVE_KEYS = {"password", "token", "authorization", "cookie", "secret", "api_key"}

_REDACTED = "[REDACTED]"


def sanitize_dict(data: dict[str, Any], max_depth: int = 3) -> dict[str, Any]:
    """Recursively redact sensitive keys and drop nested JSON strings."""
    if max_depth < 0:
        return {}

    result: dict[str, Any] = {}

    for key, value in data.items():
        lower_key = key.lower()
        if any(sensitive in lower_key for sensitive in SENSITIVE_KEYS):
            result[key] = _REDACTED
        elif isinstance(value, dict):
            result[key] = sanitize_dict(value, max_depth - 1)
        elif isinstance(value, list):
            result[key] = [
                sanitize_dict(item, max_depth - 1) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            result[key] = value

    return result


def redact_processor(
    logger: Any, method_name: str, event_dict: structlog.types.EventDict
) -> structlog.types.EventDict:
    """structlog processor: redact sensitive keys in the event dict."""
    for key in list(event_dict.keys()):
        if any(sensitive in key.lower() for sensitive in SENSITIVE_KEYS):
            event_dict[key] = _REDACTED
    return event_dict


def _inject_service(
    logger: Any, method_name: str, event_dict: structlog.types.EventDict
) -> structlog.types.EventDict:
    """structlog processor: add service name to every event."""
    event_dict.setdefault("service", SERVICE_NAME)
    return event_dict


SERVICE_NAME: str = "backend"


def add_request_id(
    logger: Any, method_name: str, event_dict: structlog.types.EventDict
) -> structlog.types.EventDict:
    """structlog processor: add request_id from contextvar when inside a request."""
    from app.core.requests import get_request_id

    request_id = get_request_id()
    if request_id:
        event_dict.setdefault("request_id", request_id)
    return event_dict


def timestamper_iso_utc(
    logger: Any, method_name: str, event_dict: structlog.types.EventDict
) -> structlog.types.EventDict:
    """structlog processor: UTC ISO 8601 timestamp with trailing Z."""
    from datetime import datetime

    event_dict["timestamp"] = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    return event_dict


# --- structlog pipeline shared by ALL loggers (structlog-native and stdlib-routed) ---

_SHARED_PROCESSORS: list[structlog.types.Processor] = [
    structlog.stdlib.add_logger_name,
    structlog.stdlib.add_log_level,
    structlog.stdlib.PositionalArgumentsFormatter(),
    timestamper_iso_utc,
    _inject_service,
    add_request_id,
    redact_processor,
    structlog.processors.StackInfoRenderer(),
    structlog.processors.format_exc_info,
    structlog.processors.UnicodeDecoder(),
]

_RENDERER: structlog.types.Processor = structlog.processors.JSONRenderer(sort_keys=False)


def _stdlib_to_structlog_formatter() -> structlog.stdlib.ProcessorFormatter:
    """ProcessorFormatter that routes stdlib records through the structlog pipeline."""
    return structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=_SHARED_PROCESSORS,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            _RENDERER,
        ],
    )


def setup_logging(log_level: str = "INFO") -> None:
    """Configure flat-JSON logging: structlog JSONRenderer as the single formatter.

    Routes uvicorn, uvicorn.error, uvicorn.access, sqlalchemy and celery
    stdlib loggers through the same ProcessorFormatter so every line is
    one flat JSON object.
    """
    global SERVICE_NAME

    import os

    SERVICE_NAME = os.getenv("SERVICE_NAME", "backend")
    level = getattr(logging, log_level.upper(), logging.INFO)

    formatter = _stdlib_to_structlog_formatter()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(level)

    # Route stdlib loggers through structlog (they propagate to root).
    for name in (
        "uvicorn",
        "uvicorn.error",
        "uvicorn.access",
        "sqlalchemy",
        "sqlalchemy.engine",
        "celery",
    ):
        std_logger = logging.getLogger(name)
        std_logger.handlers = []
        std_logger.propagate = True

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *_SHARED_PROCESSORS,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
