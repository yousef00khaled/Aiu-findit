"""Database session setup.

This module creates:
- `engine`: manages the connection to PostgreSQL.
- `SessionLocal`: a factory that creates new database sessions.
- `Base`: the parent class for all future SQLAlchemy models.
- `get_db`: a FastAPI dependency that provides a session per request.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# The engine does not connect immediately. It opens connections only
# when the database is actually used.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,  # Check that a connection is alive before using it
    connect_args={"connect_timeout": 5},  # Fail fast (seconds) if the DB is unreachable
)

# Each call to SessionLocal() creates a new, independent session.
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    """Base class for all database models (models will be added later)."""


def get_db() -> Generator[Session, None, None]:
    """Provide a database session and always close it afterwards.

    Usage in an endpoint:
        def my_endpoint(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
