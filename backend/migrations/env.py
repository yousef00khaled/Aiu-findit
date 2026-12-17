"""Alembic migration environment for the AIU FindIt backend.

- The database URL is read from the application settings
  (`app.core.config.settings.database_url`), which come from the
  DATABASE_URL environment variable or the `backend/.env` file.
  No credentials are stored in `alembic.ini`.
- All models are registered on `Base.metadata` by importing `app.models`,
  so `alembic revision --autogenerate` can detect them.

Run Alembic commands from the `backend/` folder.
"""

from logging.config import fileConfig

from sqlalchemy import create_engine, pool

from alembic import context

import app.models  # noqa: F401  (imported so all models register on Base.metadata)
from app.core.config import settings
from app.db.session import Base

# This is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Metadata of all models, used by 'autogenerate'.
target_metadata = Base.metadata

# Database URL from the application settings (same value the API uses).
# It is passed directly to SQLAlchemy instead of being written into the
# Alembic config, so special characters (e.g. "%") in passwords are safe.
DATABASE_URL = settings.database_url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    Generates SQL scripts without connecting to the database
    (e.g. `alembic upgrade head --sql`).
    """
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    Connects to the database and applies migrations directly.
    NullPool is used because a migration run is a short, one-off process.
    """
    connectable = create_engine(DATABASE_URL, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
