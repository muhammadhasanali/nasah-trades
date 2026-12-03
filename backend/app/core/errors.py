"""Application error handling and standardized error responses."""

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application error with error code and message."""

    def __init__(
        self,
        message: str,
        error_code: str = "internal_error",
        details: dict[str, Any] | None = None,
        status_code: int = 500,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        self.status_code = status_code


class ValidationError(AppError):
    """Input validation error."""

    def __init__(
        self,
        message: str = "Validation error",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, "validation_error", details, 400)


class AuthenticationError(AppError):
    """Authentication error (invalid credentials, token expired, etc.)."""

    def __init__(
        self,
        message: str = "Authentication failed",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, "authentication_error", details, 401)


class AuthorizationError(AppError):
    """Authorization error (insufficient permissions)."""

    def __init__(
        self,
        message: str = "Access denied",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, "authorization_error", details, 403)


class NotFoundError(AppError):
    """Resource not found error."""

    def __init__(
        self,
        message: str = "Resource not found",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, "not_found", details, 404)


class ConflictError(AppError):
    """Resource conflict error (e.g., duplicate email)."""

    def __init__(
        self,
        message: str = "Resource conflict",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, "conflict", details, 409)


class RateLimitError(AppError):
    """Rate limit exceeded error."""

    def __init__(
        self,
        message: str = "Rate limit exceeded",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, "rate_limit_exceeded", details, 429)


class DataStalenessError(AppError):
    """Data staleness error (market data too old)."""

    def __init__(
        self,
        message: str = "Data unavailable or stale",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, "data_staleness", details, 503)


async def app_error_handler(
    request: Request,
    exc: AppError,
) -> JSONResponse:
    """Handle application errors with standardized response format."""
    import uuid

    request_id = str(uuid.uuid4())

    return JSONResponse(
        status_code=exc.status_code,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
                "request_id": request_id,
            }
        },
    )


async def authentication_error_handler(
    request: Request,
    exc: AuthenticationError,
) -> JSONResponse:
    """Handle authentication errors."""
    import uuid

    request_id = str(uuid.uuid4())

    return JSONResponse(
        status_code=401,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": "authentication_error",
                "message": exc.message,
                "details": exc.details,
                "request_id": request_id,
            }
        },
    )


async def authorization_error_handler(
    request: Request,
    exc: AuthorizationError,
) -> JSONResponse:
    """Handle authorization errors."""
    import uuid

    request_id = str(uuid.uuid4())

    return JSONResponse(
        status_code=403,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": "authorization_error",
                "message": exc.message,
                "details": exc.details,
                "request_id": request_id,
            }
        },
    )


async def validation_exception_handler(request: Request, exc: Any) -> JSONResponse:
    """Handle Pydantic validation errors."""
    import uuid

    request_id = str(uuid.uuid4())

    details = {"errors": getattr(exc, "errors", lambda: [])()}
    if hasattr(exc, "message"):
        details["message"] = str(getattr(exc, "message"))

    return JSONResponse(
        status_code=400,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": "validation_error",
                "message": "Request validation failed",
                "details": details,
                "request_id": request_id,
            }
        },
    )


async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unhandled exceptions without leaking details in production."""
    import traceback
    import uuid

    request_id = str(uuid.uuid4())

    # Log the full traceback
    import structlog

    logger = structlog.get_logger()
    logger.error(
        "Unhandled exception",
        path=request.url.path,
        method=request.method,
        request_id=request_id,
        exc_info=exc,
    )

    return JSONResponse(
        status_code=500,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": "internal_error",
                "message": "An unexpected error occurred",
                "details": {} if True else {"traceback": traceback.format_exc()},
                "request_id": request_id,
            }
        },
    )