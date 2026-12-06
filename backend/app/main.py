"""Main FastAPI application entry point."""

from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

import redis.asyncio as redis
import structlog
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1 import router as api_router
from app.api.v1.health import router as health_router
from app.core.config import settings
from app.core.errors import (
    AppError,
    AuthenticationError,
    AuthorizationError,
    app_error_handler,
    authentication_error_handler,
    authorization_error_handler,
    internal_error_handler,
    not_found_error_handler,
    validation_exception_handler,
)
from app.core.logging import setup_logging
from app.core.requests import generate_request_id, set_request_id

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan events."""
    # Startup
    logger.info("Starting Nasah Trades application")
    setup_logging(settings.LOG_LEVEL)

    # Initialize Redis connection
    app.state.redis = redis.from_url(str(settings.REDIS_URL))

    yield

    # Shutdown
    logger.info("Shutting down Nasah Trades application")
    await app.state.redis.close()


app = FastAPI(
    title="Nasah Trades API",
    version="0.1.0",
    description="Crypto swing trading signal generator API",
    openapi_url="/openapi.json" if settings.DEBUG else None,
    docs_url="/docs" if settings.DEBUG else None,
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-RateLimit-Limit"],
)


@app.middleware("http")
async def request_and_logging_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Add request ID and log requests."""
    import time

    start = time.perf_counter()

    request_id = generate_request_id()
    set_request_id(request_id)
    request.state.request_id = request_id

    logger.info(
        "request_started",
        method=request.method,
        path=request.url.path,
        request_id=request_id,
    )

    response = await call_next(request)

    duration_ms = round((time.perf_counter() - start) * 1000, 2)

    logger.info(
        "request_completed",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=duration_ms,
        request_id=request_id,
    )

    response.headers["X-Request-ID"] = request_id
    return response


# Exception handlers with isinstance narrowing wrappers


async def _app_error_wrapper(request: Request, exc: Exception) -> JSONResponse:
    """Wrapper for AppError handler with isinstance narrowing."""
    if isinstance(exc, AppError):
        return await app_error_handler(request, exc)
    return await internal_error_handler(request, exc)


async def _authentication_error_wrapper(request: Request, exc: Exception) -> JSONResponse:
    """Wrapper for AuthenticationError handler with isinstance narrowing."""
    if isinstance(exc, AuthenticationError):
        return await authentication_error_handler(request, exc)
    return await internal_error_handler(request, exc)


async def _authorization_error_wrapper(request: Request, exc: Exception) -> JSONResponse:
    """Wrapper for AuthorizationError handler with isinstance narrowing."""
    if isinstance(exc, AuthorizationError):
        return await authorization_error_handler(request, exc)
    return await internal_error_handler(request, exc)


async def _validation_exception_wrapper(request: Request, exc: Exception) -> JSONResponse:
    """Wrapper for RequestValidationError handler with isinstance narrowing."""
    if isinstance(exc, RequestValidationError):
        return await validation_exception_handler(request, exc)
    return await internal_error_handler(request, exc)


async def _starlette_http_exception_wrapper(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Wrapper for StarletteHTTPException handler with isinstance narrowing."""
    if isinstance(exc, StarletteHTTPException):
        return await not_found_error_handler(request, exc)
    return await internal_error_handler(request, exc)


async def _internal_error_wrapper(request: Request, exc: Exception) -> JSONResponse:
    """Wrapper for internal error handler (catches all unhandled exceptions)."""
    return await internal_error_handler(request, exc)


app.add_exception_handler(AppError, _app_error_wrapper)
app.add_exception_handler(AuthenticationError, _authentication_error_wrapper)
app.add_exception_handler(AuthorizationError, _authorization_error_wrapper)
app.add_exception_handler(RequestValidationError, _validation_exception_wrapper)
app.add_exception_handler(StarletteHTTPException, _starlette_http_exception_wrapper)
app.add_exception_handler(Exception, _internal_error_wrapper)

# Health endpoints
app.include_router(health_router, prefix="/api/v1/health", tags=["health"])

# API router
app.include_router(api_router, prefix="/api/v1")


# Root endpoint
@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {"message": "Nasah Trades API", "version": "0.1.0"}


__all__ = ["app"]
