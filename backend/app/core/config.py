"""Application configuration.

Settings are read from environment variables (and from a local `.env`
file, if present). The values below are safe defaults for local
development only. Never put real secrets in this file.
"""

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # General application settings
    app_name: str = "AIU FindIt API"
    app_version: str = "0.1.0"
    app_env: str = "development"  # development | production
    debug: bool = False

    # Allowed frontend origins for CORS (comma-separated in the .env file).
    # The default is the Vite development server.
    cors_origins: str = "http://localhost:5173"

    # Database connection URL (SQLAlchemy format), read from DATABASE_URL.
    # Format: postgresql+psycopg://<user>:<password>@<host>:<port>/<database>
    # The default contains no credentials on purpose. Set the real value in
    # your local `.env` file (see `.env.example`).
    database_url: str = "postgresql+psycopg://localhost:5432/aiu_findit"
    # Optional host override (e.g. `db` inside Docker Compose) that preserves
    # all other parts of DATABASE_URL.
    postgres_host: str | None = None

    # JWT authentication settings (SECRET_KEY must be provided via environment/.env).
    secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Amazon S3 settings (credentials are resolved via IAM role / AWS SDK chain).
    aws_region: str | None = None
    s3_bucket_name: str | None = None
    s3_presigned_url_expire_seconds: int = Field(default=300, ge=1, le=3600)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def apply_postgres_host_override(self) -> "Settings":
        """Override only the hostname in database_url when POSTGRES_HOST is set."""
        host = (self.postgres_host or "").strip()
        if host:
            parsed = make_url(self.database_url)
            self.database_url = parsed.set(host=host).render_as_string(
                hide_password=False
            )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        """Return CORS origins as a list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (created only once)."""
    return Settings()


settings = get_settings()
