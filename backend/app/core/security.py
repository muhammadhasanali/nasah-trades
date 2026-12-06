"""Security utilities: password hashing, JWT tokens, CSRF."""

import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import settings

ph = PasswordHasher(
    time_cost=2,
    memory_cost=102400,  # 100 MB
    parallelism=8,
    hash_len=64,
    salt_len=16,
)


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its hash."""
    try:
        return ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def check_password_strength(password: str) -> tuple[bool, str | None]:
    """Check if password meets requirements (min length, common password check)."""
    if len(password) < settings.PASSWORD_MIN_LENGTH:
        return False, f"Password must be at least {settings.PASSWORD_MIN_LENGTH} characters"

    common_passwords = {
        "password",
        "password123",
        "123456",
        "12345678",
        "qwerty",
        "abc123",
        "letmein",
        "monkey",
        "dragon",
        "master",
        "admin",
        "login",
        "welcome",
        "shadow",
        "sunshine",
    }

    if password.lower() in common_passwords:
        return False, "Password is too common"

    return True, None


def _get_secret_key() -> bytes:
    """Get the secret key as bytes for JWT signing."""
    return settings.SECRET_KEY.encode("utf-8")


def create_access_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    to_encode["iat"] = int(time.time())

    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_TTL_MINUTES)

    to_encode["exp"] = int(expire.timestamp())
    to_encode["type"] = "access"

    return jwt.encode(
        to_encode,
        _get_secret_key(),
        algorithm="HS256",
    )


def create_refresh_token(
    data: dict[str, Any],
    family_id: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a JWT refresh token."""
    to_encode = data.copy()
    to_encode["iat"] = int(time.time())

    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_TTL_DAYS)

    to_encode["exp"] = int(expire.timestamp())
    to_encode["type"] = "refresh"
    to_encode["family_id"] = family_id

    return jwt.encode(
        to_encode,
        _get_secret_key(),
        algorithm="HS256",
    )


def decode_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT token."""
    try:
        payload = jwt.decode(
            token,
            _get_secret_key(),
            algorithms=["HS256"],
            options={"verify_exp": True, "require": ["exp", "iat", "type"]},
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired")
    except jwt.InvalidTokenError as e:
        raise ValueError(f"Invalid token: {e}")


def hash_token(token: str) -> str:
    """Hash a token for storage (using SHA-256 for refresh token family comparison)."""
    return hashlib.sha256(token.encode()).hexdigest()


def generate_token_family_id() -> str:
    """Generate a unique family ID for token rotation."""
    return secrets.token_urlsafe(32)


def generate_email_verification_token() -> str:
    """Generate a secure email verification token."""
    return secrets.token_urlsafe(32)


def generate_password_reset_token() -> str:
    """Generate a secure password reset token."""
    return secrets.token_urlsafe(32)


def generate_csrf_token() -> str:
    """Generate a CSRF token for double-submit protection."""
    return secrets.token_urlsafe(32)


def validate_csrf_token(request_token: str, cookie_token: str) -> bool:
    """Validate CSRF token using constant-time comparison."""
    return hmac.compare_digest(request_token, cookie_token)


def compute_request_checksum(method: str, path: str, body: bytes) -> str:
    """Compute a checksum for request integrity verification."""
    data = f"{method.upper()}:{path}:{body.hex()}"
    return hashlib.sha256(data.encode()).hexdigest()


class SessionManager:
    """Manage user sessions and token validation."""

    def __init__(self, redis_client: Any) -> None:
        self.redis = redis_client

    async def is_token_revoked(self, token_hash: str) -> bool:
        """Check if a refresh token has been revoked."""
        key = f"revoked_token:{token_hash}"
        result = await self.redis.exists(key)
        return bool(result == 1)

    async def revoke_token_family(self, family_id: str) -> None:
        """Revoke all tokens in a family."""
        key = f"token_family:{family_id}"
        revoked_key = f"revoked_family:{family_id}"

        # Get all tokens in the family
        tokens = await self.redis.smembers(key)
        if tokens:
            # Mark each token as revoked
            pipe = self.redis.pipeline()
            for token_hash in tokens:
                pipe.setex(f"revoked_token:{token_hash.decode()}", 86400 * 30, "1")
            await pipe.execute()

        # Store revoked family for quick lookup
        await self.redis.setex(revoked_key, 86400 * 30, "1")

    async def is_family_revoked(self, family_id: str) -> bool:
        """Check if a token family has been revoked."""
        key = f"revoked_family:{family_id}"
        result = await self.redis.exists(key)
        return bool(result == 1)

    def get_access_token_expires(self) -> datetime:
        """Get the expiration time for access tokens."""
        return datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_TTL_MINUTES)

    def get_refresh_token_expires(self) -> datetime:
        """Get the expiration time for refresh tokens."""
        return datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_TTL_DAYS)
