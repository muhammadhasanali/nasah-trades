"""Main FastAPI application entry point."""

import uuid
from contextlib import asynccontextmanager
from typing import Any

import redis.asyncio as redis
import structlog
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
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
from app.core.requests import generate_request_id, request_id_var, set_request_id
from app.core.security import generate_csrf_token

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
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
async def request_and_logging_middleware(request: Request, call_next):
    """Add request ID and log requests."""
    request_id = generate_request_id()
    set_request_id(request_id)
    request.state.request_id = request_id

    logger.info(
        "request_started",
        method=request.method,
        path=request.url.path,
        query_params=dict(request.query_params),
        request_id=request_id,
    )

    response = await call_next(request)

    logger.info(
        "request_completed",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=0,  # Would need timing wrapper for accurate measurement
        request_id=request_id,
    )

    response.headers["X-Request-ID"] = request_id
    return response


# Exception handlers
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(AuthenticationError, authentication_error_handler)
app.add_exception_handler(AuthorizationError, authorization_error_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(StarletteHTTPException, not_found_error_handler)
app.add_exception_handler(Exception, internal_error_handler)

# Health endpoints
app.include_router(health_router, prefix="/api/v1/health", tags=["health"])

# API router
app.include_router(api_router, prefix="/api/v1")


# Root endpoint
@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {"message": "Nasah Trades API", "version": "0.1.0"}


# Test endpoint that requires auth
@app.get("/test-auth", include_in_schema=False)
async def test_auth(current_user: dict[str, Any] = Depends()):
    """Test endpoint to verify auth implementation."""
    return {"message": "Auth works", "user": current_user.get("sub")}


__all__ = ["app"]