"""Unit tests for application configuration and POSTGRES_HOST override."""

from sqlalchemy.engine import make_url

from app.core.config import Settings


def test_database_url_preserved_when_postgres_host_unset() -> None:
    """Without POSTGRES_HOST, database_url keeps its original hostname."""
    base_url = "postgresql+psycopg://dev_user:dev_pass@localhost:5432/aiu_findit?sslmode=disable"
    cfg = Settings(_env_file=None, database_url=base_url)

    assert cfg.postgres_host is None
    assert cfg.database_url == base_url
    assert make_url(cfg.database_url).host == "localhost"


def test_postgres_host_overrides_only_hostname() -> None:
    """Setting POSTGRES_HOST=db replaces only host, keeping user, password, port, db, and query."""
    base_url = "postgresql+psycopg://dev_user:p%40ssword@localhost:5433/aiu_findit?sslmode=require&connect_timeout=5"
    cfg = Settings(_env_file=None, database_url=base_url, postgres_host="db")

    parsed = make_url(cfg.database_url)
    assert parsed.drivername == "postgresql+psycopg"
    assert parsed.username == "dev_user"
    assert parsed.password == "p@ssword"
    assert parsed.host == "db"
    assert parsed.port == 5433
    assert parsed.database == "aiu_findit"
    assert parsed.query == {"sslmode": "require", "connect_timeout": "5"}
