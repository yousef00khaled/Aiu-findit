"""API routes for authentication."""

import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http_status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.auth import TokenResponse, UserLogin, UserRegister, UserResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Register a new student account",
    description=(
        "Public registration endpoint for students. "
        "Hashes the password with Argon2 and always assigns the `STUDENT` role."
    ),
    responses={
        http_status.HTTP_201_CREATED: {"description": "Student registered successfully"},
        http_status.HTTP_409_CONFLICT: {"description": "Email is already registered"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error while registering user"
        },
    },
)
def register_student(
    payload: UserRegister,
    db: Session = Depends(get_db),
) -> User:
    """Create a new STUDENT user with an Argon2-hashed password."""
    try:
        existing_id = db.scalar(select(User.id).where(User.email == payload.email))
    except SQLAlchemyError as error:
        logger.error("Failed to check existing email during registration: %s", error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not register user",
        ) from error

    if existing_id is not None:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Email is already registered.",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError as error:
        db.rollback()
        logger.warning("Duplicate email registration conflict: %s", error)
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Email is already registered.",
        ) from error
    except SQLAlchemyError as error:
        db.rollback()
        logger.error("Failed to register user in database: %s", error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not register user",
        ) from error

    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Log in and obtain a JWT access token",
    description=(
        "Authenticate with email and password. Returns a signed JWT bearer token "
        "containing the user's UUID (`sub`) and `role`."
    ),
    responses={
        http_status.HTTP_200_OK: {"description": "Login successful"},
        http_status.HTTP_401_UNAUTHORIZED: {"description": "Invalid email or password"},
        http_status.HTTP_403_FORBIDDEN: {"description": "User account is inactive"},
        http_status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Database error during login"
        },
    },
)
def login_user(
    payload: UserLogin,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Verify credentials and return a JWT access token."""
    try:
        user = db.scalar(select(User).where(User.email == payload.email))
    except SQLAlchemyError as error:
        logger.error("Failed to look up user during login: %s", error)
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not process login",
        ) from error

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

    access_token = create_access_token(subject=user.id, role=user.role.value)
    return TokenResponse(access_token=access_token, token_type="bearer")


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Get the currently authenticated user",
    description="Return safe profile information for the user identified by the Bearer JWT.",
    responses={
        http_status.HTTP_200_OK: {"description": "Authenticated user profile"},
        http_status.HTTP_401_UNAUTHORIZED: {"description": "Missing or invalid token"},
        http_status.HTTP_403_FORBIDDEN: {"description": "User account is inactive"},
    },
)
def read_current_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Return the currently authenticated user."""
    return current_user
