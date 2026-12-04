"""Rate limiting implementation using Redis."""

import time
from typing import Callable

import redis.asyncio as redis
from fastapi import Depends, HTTPException, Request
from fastapi.security.utils import get_authorization_scheme_param

from app.core.config import settings
from app.core.errors import RateLimitError


class RateLimiter:
    """Redis-backed rate limiter using sliding window counter."""

    def __init__(self, redis_client: redis.Redis) -> None:
        self.redis = redis_client

    async def is_rate_limited(
        self,
        key: str,
        limit: int,
        window_seconds: int,
    ) -> tuple[bool, int | None]:
        """
        Check if request is rate limited.

        Returns:
            Tuple of (is_limited, remaining_requests)
        """
        now = time.time()
        window_start = now - window_seconds

        # Use sorted set to store request timestamps
        pipeline = self.redis.pipeline()
        pipeline.zremrangebyscore(key, 0, window_start)
        pipeline.zcard(key)
        pipeline.zadd(key, {str(now): now})
        pipeline.expire(key, window_seconds)
        results = await pipeline.execute()

        current_count = results[1]
        remaining = max(0, limit - current_count)

        return current_count >= limit, remaining if current_count < limit else 0

    async def get_rate_limit_headers(
        self,
        key: str,
        limit: int,
        window_seconds: int,
    ) -> dict[str, int]:
        """Get rate limit headers for response."""
        now = time.time()
        window_start = now - window_seconds

        await self.redis.zremrangebyscore(key, 0, window_start)
        current_count = await self.redis.zcard(key)

        remaining = max(0, limit - current_count)
        reset_at = int(now + window_seconds)

        return {
            "X-RateLimit-Limit": limit,
            "X-RateLimit-Remaining": remaining,
            "X-RateLimit-Reset": reset_at,
        }


def parse_rate_limit(rate_limit: str) -> tuple[int, int]:
    """Parse rate limit string like '100/minute' into (limit, window_seconds)."""
    parts = rate_limit.split("/")
    if len(parts) != 2:
        raise ValueError(f"Invalid rate limit format: {rate_limit}")

    limit = int(parts[0])
    window_str = parts[1]

    if window_str.endswith("minute"):
        window_seconds = 60
    elif window_str.endswith("minutes"):
        window_seconds = 60
    elif window_str.endswith("hour"):
        window_seconds = 3600
    elif window_str.endswith("hours"):
        window_seconds = 3600
    elif window_str.endswith("day"):
        window_seconds = 86400
    elif window_str.endswith("days"):
        window_seconds = 86400
    elif window_str.isdigit():
        window_seconds = int(window_str)
    else:
        raise ValueError(f"Unknown rate limit window: {window_str}")

    return limit, window_seconds


def create_rate_limiter(redis_client: redis.Redis) -> RateLimiter:
    """Factory function to create rate limiter."""
    return RateLimiter(redis_client)


def rate_limit(
    rate_limit: str,
    key_prefix: str = "rate_limit",
) -> Callable:
    """
    Decorator/factory for FastAPI rate limiting.

    Usage:
        app = FastAPI(dependencies=[rate_limit("100/minute")])
    """
    limit, window_seconds = parse_rate_limit(rate_limit)

    async def dependency(
        request: Request,
        rate_limiter: RateLimiter = Depends(),
    ) -> None:
        # Get client identifier (IP + optional user ID)
        client_ip = request.client.host if request.client else "unknown"
        user_id = getattr(request.state, "user_id", None)

        if user_id:
            key = f"{key_prefix}:{user_id}"
        else:
            key = f"{key_prefix}:{client_ip}"

        is_limited, remaining = await rate_limiter.is_rate_limited(
            key, limit, window_seconds
        )

        if is_limited:
            raise RateLimitError(
                f"Rate limit exceeded: {limit} requests per {window_seconds}s",
                {
                    "limit": limit,
                    "window_seconds": window_seconds,
                    "key": key_prefix,
                },
            )

        # Add rate limit headers to response
        if remaining is not None:
            request.state.rate_limit_remaining = remaining

    return dependency


class RateLimitMiddleware:
    """Middleware to add rate limit headers to all responses."""

    def __init__(self, app, redis_client: redis.Redis) -> None:
        self.app = app
        self.redis = redis_client
        self.limiter = RateLimiter(redis_client)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Extract path for rate limiting if needed
        path = scope.get("path", "/")
        request = Request(scope)

        # Add rate limit headers placeholder
        # Actual rate limiting is done per-endpoint via dependency

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                # Ensure headers are present
                headers = dict(message.get("headers", []))
                message["headers"] = list(headers.items())
            await send(message)

        await self.app(scope, receive, send_wrapper)