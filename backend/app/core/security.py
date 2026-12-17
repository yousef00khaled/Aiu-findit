"""Password hashing (Argon2) and JWT token utilities."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

# Uses Argon2id by default via pwdlib's recommended configuration.
password_hasher = PasswordHash.recommended()


class TokenError(Exception):
    """Raised when a JWT access token is invalid or expired."""


def hash_password(password: str) -> str:
    """Hash a plain-text password using Argon2."""
    return password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored Argon2 hash."""
    return password_hasher.verify(plain_password, hashed_password)


def _get_secret_key() -> str:
    """Return the configured JWT secret key or fail loudly if missing."""
    if not settings.secret_key:
        raise RuntimeError("SECRET_KEY is not configured.")
    return settings.secret_key


def create_access_token(
    subject: str | uuid.UUID,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token with sub, role, iat, and exp claims."""
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(
        payload,
        _get_secret_key(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify signature, algorithm, and expiration of a JWT and return its payload."""
    try:
        return jwt.decode(
            token,
            _get_secret_key(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat"]},
        )
    except jwt.PyJWTError as error:
        raise TokenError("Invalid or expired access token.") from error
