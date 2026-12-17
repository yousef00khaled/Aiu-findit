"""Pydantic schemas for authentication and user registration."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.models.user import UserRole


class UserRegister(BaseModel):
    """Schema for public student registration.

    Does not accept `role`, `is_active`, `id`, or `created_at` from clients.
    """

    full_name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    ]
    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Trim and lowercase email addresses before validation."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("password", mode="after")
    @classmethod
    def reject_blank_password(cls, value: str) -> str:
        """Reject passwords made up solely of whitespace."""
        if not value.strip():
            raise ValueError("Password cannot be blank")
        return value


class UserResponse(BaseModel):
    """Safe public representation of a User (never includes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: EmailStr
    role: UserRole
    is_active: bool
    created_at: datetime


class UserLogin(BaseModel):
    """Schema for email/password login requests."""

    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Trim and lowercase email addresses before validation."""
        if isinstance(value, str):
            return value.strip().lower()
        return value


class TokenResponse(BaseModel):
    """Schema for JWT access token responses."""

    access_token: str
    token_type: str = "bearer"
