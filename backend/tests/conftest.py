"""Shared pytest fixtures using an isolated in-memory SQLite database.

Tests never read or modify the development PostgreSQL database.
"""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (register all ORM models on Base.metadata)
from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.db.session import Base, get_db
from app.main import app
from app.models.user import User, UserRole

TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autocommit=False,
    autoflush=False,
)


@pytest.fixture(autouse=True)
def _test_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use an isolated test-only SECRET_KEY so tests do not depend on .env."""
    monkeypatch.setattr(
        settings,
        "secret_key",
        "isolated-test-only-secret-key-32-bytes-min",
    )


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Create fresh tables for each test and drop them afterwards."""
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test session."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def student_user(db_session: Session) -> User:
    """Create an active STUDENT user in the test database."""
    user = User(
        full_name="Test Student",
        email="student@aiu.edu",
        password_hash=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def staff_user(db_session: Session) -> User:
    """Create an active STAFF user in the test database."""
    user = User(
        full_name="Test Staff",
        email="staff@aiu.edu",
        password_hash=hash_password("StaffPass123!"),
        role=UserRole.STAFF,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def student_headers(student_user: User) -> dict[str, str]:
    """Authorization headers for the test STUDENT user."""
    token = create_access_token(subject=student_user.id, role=student_user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def staff_headers(staff_user: User) -> dict[str, str]:
    """Authorization headers for the test STAFF user."""
    token = create_access_token(subject=staff_user.id, role=staff_user.role.value)
    return {"Authorization": f"Bearer {token}"}
