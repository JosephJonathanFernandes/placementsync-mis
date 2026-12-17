"""Alembic environment for PlacementSync.

Two things worth knowing:

* The URL comes from ``app.core.config`` (``DATABASE_URL``), unless a caller
  already supplied one — ``tests/test_migrations.py`` does that to migrate a
  throwaway database without disturbing the application's engine.
* ``render_as_batch`` is enabled for SQLite. SQLite cannot ``ALTER COLUMN``, so
  without batch mode every column change fails on the development database.
"""

from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# Make `app` importable when alembic runs from the backend directory.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import app.models  # noqa: F401,E402  (registers every table on Base.metadata)
from app.core.config import settings  # noqa: E402
from app.models.base import Base  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    """Prefer the URL a caller set, otherwise fall back to application config."""
    configured = config.get_main_option("sqlalchemy.url")
    return configured or settings.database_url


def _is_sqlite(url: str) -> bool:
    return url.startswith("sqlite")


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of executing it (`alembic upgrade --sql`)."""
    url = _database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        # Batch mode reflects the live table to rebuild it, which offline mode
        # cannot do. Emit plain ALTER/CREATE statements instead; offline SQL is
        # for review, and online SQLite migrations still use batch mode.
        render_as_batch=False,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _database_url()

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=_is_sqlite(_database_url()),
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
