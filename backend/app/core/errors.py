"""Application error handling and standardized error responses."""

import uuid
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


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


def _generate_request_id(request: Request | None = None) -> str:
    """Generate request ID, using existing one from request state if available."""
    if request is not None and hasattr(request.state, "request_id"):
        request_id: str = request.state.request_id
        return request_id
    return str(uuid.uuid4())


async def app_error_handler(
    request: Request,
    exc: AppError,
) -> JSONResponse:
    """Handle application errors with standardized response format."""
    request_id = _generate_request_id(request)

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
    request_id = _generate_request_id(request)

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
    request_id = _generate_request_id(request)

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


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle Pydantic validation errors."""
    request_id = _generate_request_id(request)

    details = {"errors": exc.errors()}
    message = "Request validation failed"
    if exc.errors():
        first_error = exc.errors()[0]
        if "loc" in first_error and len(first_error["loc"]) > 0:
            field = ".".join(str(loc) for loc in first_error["loc"])
            message = f"Validation error in {field}: {first_error.get('msg', 'invalid')}"

    return JSONResponse(
        status_code=422,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": "validation_error",
                "message": message,
                "details": details,
                "request_id": request_id,
            }
        },
    )


async def not_found_error_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Handle HTTP 404 and other HTTP exceptions."""
    request_id = _generate_request_id(request)

    if exc.status_code == 404:
        return JSONResponse(
            status_code=404,
            headers={"X-Request-ID": request_id},
            content={
                "error": {
                    "code": "not_found",
                    "message": "The requested resource was not found",
                    "details": {"path": request.url.path},
                    "request_id": request_id,
                }
            },
        )

    # For other HTTP exceptions (400, 401, 403, etc.)
    from http import HTTPStatus

    phrase = None
    try:
        phrase = HTTPStatus(exc.status_code).phrase
    except ValueError:
        pass

    # Use HTTPStatus for phrase since get_reason() may not exist on Starlette HTTPException
    if phrase:
        code = phrase.lower().replace(" ", "_").replace("-", "_")
    else:
        code = f"http_error_{exc.status_code}"

    return JSONResponse(
        status_code=exc.status_code,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": code,
                "message": exc.detail if exc.detail else "HTTP error occurred",
                "details": {"path": request.url.path} if exc.status_code == 404 else {},
                "request_id": request_id,
            }
        },
    )


async def internal_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unhandled exceptions without leaking details in production."""
    request_id = _generate_request_id(request)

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
                "details": {},
                "request_id": request_id,
            }
        },
    )


__all__ = [
    "AppError",
    "AuthenticationError",
    "AuthorizationError",
    "ConflictError",
    "DataStalenessError",
    "NotFoundError",
    "RateLimitError",
    "ValidationError",
    "app_error_handler",
    "authentication_error_handler",
    "authorization_error_handler",
    "internal_error_handler",
    "not_found_error_handler",
    "validation_exception_handler",
]
