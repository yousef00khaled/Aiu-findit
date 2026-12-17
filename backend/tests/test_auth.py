"""Tests for student registration and password hashing."""

import uuid
from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User, UserRole


@pytest.fixture(autouse=True)
def _test_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use an isolated test-only SECRET_KEY so tests do not depend on .env."""
    monkeypatch.setattr(
        settings,
        "secret_key",
        "isolated-test-only-secret-key-32-bytes-min",
    )


def _register_payload(**overrides) -> dict:
    """Return a valid registration payload."""
    data = {
        "full_name": "  Amina Ali  ",
        "email": "Amina@AIU.EDU",
        "password": "StrongPassword123!",
    }
    data.update(overrides)
    return data


def test_register_student_success_and_hashes_password(
    client: TestClient, db_session: Session
) -> None:
    """POST /api/v1/auth/register creates a STUDENT with Argon2 hash and safe response."""
    response = client.post("/api/v1/auth/register", json=_register_payload())

    assert response.status_code == 201
    body = response.json()
    assert uuid.UUID(body["id"])
    assert body["full_name"] == "Amina Ali"
    assert body["email"] == "amina@aiu.edu"
    assert body["role"] == "STUDENT"
    assert body["is_active"] is True
    assert body["created_at"] is not None
    assert "password" not in body
    assert "password_hash" not in body

    user_in_db = db_session.scalar(select(User).where(User.email == "amina@aiu.edu"))
    assert user_in_db is not None
    assert user_in_db.password_hash != "StrongPassword123!"
    assert user_in_db.password_hash.startswith("$argon2")
    assert verify_password("StrongPassword123!", user_in_db.password_hash) is True


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    """Registering an already-used email (even with different casing) returns 409."""
    first = client.post("/api/v1/auth/register", json=_register_payload())
    assert first.status_code == 201

    duplicate = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email="amina@aiu.edu"),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Email is already registered."


def test_register_cannot_assign_staff_role(
    client: TestClient, db_session: Session
) -> None:
    """Public registration ignores any client-supplied role and assigns STUDENT."""
    response = client.post(
        "/api/v1/auth/register",
        json=_register_payload(role="STAFF", is_active=False),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "STUDENT"
    assert body["is_active"] is True

    user_in_db = db_session.scalar(select(User).where(User.email == "amina@aiu.edu"))
    assert user_in_db.role is UserRole.STUDENT


@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"full_name": "   ", "email": "a@aiu.edu", "password": "StrongPassword123"},
        {"full_name": "Amina", "email": "not-an-email", "password": "StrongPassword123"},
        {"full_name": "Amina", "email": "a@aiu.edu", "password": "short"},
        {"full_name": "Amina", "email": "a@aiu.edu", "password": "        "},
    ],
)
def test_register_invalid_inputs_return_422(
    client: TestClient, bad_payload: dict
) -> None:
    """POST /api/v1/auth/register rejects invalid names, emails, and passwords with 422."""
    response = client.post("/api/v1/auth/register", json=bad_payload)
    assert response.status_code == 422


def test_login_success_returns_bearer_jwt_with_sub_and_role(client: TestClient) -> None:
    """POST /api/v1/auth/login returns a valid JWT containing user UUID sub and role."""
    reg = client.post("/api/v1/auth/register", json=_register_payload()).json()

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "  AMINA@AIU.EDU  ", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and body["access_token"]
    assert "password" not in body and "password_hash" not in body

    claims = decode_access_token(body["access_token"])
    assert claims["sub"] == reg["id"]
    assert claims["role"] == "STUDENT"
    assert "iat" in claims and "exp" in claims


def test_login_wrong_password_returns_401(client: TestClient) -> None:
    """Login with wrong password returns generic 401."""
    client.post("/api/v1/auth/register", json=_register_payload())

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "amina@aiu.edu", "password": "WrongPassword123!"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid email or password."


def test_login_unknown_email_returns_401(client: TestClient) -> None:
    """Login with unknown email returns the same generic 401."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@aiu.edu", "password": "StrongPassword123!"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid email or password."


def test_login_inactive_user_returns_403(
    client: TestClient, db_session: Session
) -> None:
    """Inactive accounts cannot log in and receive HTTP 403."""
    inactive_user = User(
        full_name="Inactive Staff",
        email="inactive@aiu.edu",
        password_hash=hash_password("StrongPassword123!"),
        role=UserRole.STAFF,
        is_active=False,
    )
    db_session.add(inactive_user)
    db_session.commit()

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@aiu.edu", "password": "StrongPassword123!"},
    )
    assert resp.status_code == 403
    assert resp.json()["detail"] == "User account is inactive."


def test_decode_expired_token_raises_token_error() -> None:
    """Expired JWTs are rejected by decode_access_token."""
    expired_token = create_access_token(
        subject=uuid.uuid4(),
        role="STUDENT",
        expires_delta=timedelta(seconds=-5),
    )
    with pytest.raises(TokenError):
        decode_access_token(expired_token)


def test_decode_invalid_signature_raises_token_error() -> None:
    """Tokens signed with a different secret key are rejected."""
    forged_token = jwt.encode(
        {"sub": str(uuid.uuid4()), "role": "STAFF", "iat": 1, "exp": 9999999999},
        "wrong-secret-key-at-least-32-bytes-long",
        algorithm="HS256",
    )
    with pytest.raises(TokenError):
        decode_access_token(forged_token)
