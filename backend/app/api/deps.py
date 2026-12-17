"""Reusable authentication and authorization dependencies."""

import logging
import uuid

from fastapi import Depends, HTTPException
from fastapi import status as http_status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import TokenError, decode_access_token
from app.db.session import get_db
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

# auto_error=False lets us consistently return 401 Unauthorized (instead of 403)
# when the Authorization header is missing.
bearer_scheme = HTTPBearer(auto_error=False)

_UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate a Bearer JWT and return the active User from PostgreSQL."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
            headers=_UNAUTHORIZED_HEADERS,
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except TokenError as error:
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
            headers=_UNAUTHORIZED_HEADERS,
        ) from error

    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except (KeyError, ValueError, TypeError) as error:
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
            headers=_UNAUTHORIZED_HEADERS,
        ) from error

    try:
        user = db.get(User, user_id)
    except SQLAlchemyError as error:
        logger.error("Failed to load authenticated user %s: %s", user_id, error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not authenticate user.",
        ) from error

    if user is None:
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
            headers=_UNAUTHORIZED_HEADERS,
        )

    if not user.is_active:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

    return user


def require_staff(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user has the STAFF role."""
    if current_user.role is not UserRole.STAFF:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Staff privileges required.",
        )
    return current_user
