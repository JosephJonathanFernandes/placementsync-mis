"""Schema management.

Two mechanisms, used for different jobs:

* **Alembic migrations** are the only way the schema changes in a real
  deployment. ``prepare_database()`` runs ``upgrade head`` at startup so a
  deployed instance never boots against a schema it does not understand.
* **``create_all``** is kept for the test suite, where the schema is thrown
  away between runs and migration speed matters.

The awkward case is a database created by ``create_all`` before migrations
existed: it has all the tables but no ``alembic_version`` row. Stamping it as
``head`` would be a lie if the models have grown since, so after stamping we
compare the live schema against the models and refuse to start on a mismatch.
Failing loudly at boot beats ``UndefinedColumn`` halfway through a request.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.engine import Engine

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.core.config import settings
from app.core.database import Base, get_engine
from app.core.logging import logger

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def _alembic_config():
    from alembic.config import Config

    if not ALEMBIC_INI.exists():
        raise RuntimeError(
            f"alembic.ini not found at {ALEMBIC_INI}. It must ship next to the "
            "app package (see backend/Dockerfile)."
        )

    config = Config(str(ALEMBIC_INI))
    # Percent signs are interpolation markers in ConfigParser.
    config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
    return config


def schema_drift(engine: Engine | None = None) -> list[str]:
    """Return human-readable differences between the models and the database.

    Only covers what a deployment actually breaks on: missing tables and
    missing columns. Extra columns are ignored — they are harmless and often
    deliberate during a rolling deploy.
    """
    inspector = inspect(engine or get_engine())
    existing_tables = set(inspector.get_table_names())
    problems: list[str] = []

    if not Base.metadata.tables:
        # Without this the comparison below is a silent no-op, and
        # `python -c "verify_schema()"` would "verify" nothing at all.
        raise RuntimeError(
            "No models are registered on Base.metadata; import app.models first."
        )

    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            problems.append(f"table {table.name!r} is missing")
            continue

        existing_columns = {column["name"] for column in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name not in existing_columns:
                problems.append(f"column {table.name}.{column.name} is missing")

    return problems


def verify_schema() -> None:
    """Raise if the database cannot serve the current models."""
    problems = schema_drift()
    if not problems:
        return

    details = "\n".join(f"  - {problem}" for problem in problems)
    raise RuntimeError(
        "The database schema does not match the models:\n"
        f"{details}\n\n"
        "Run `alembic upgrade head` against this database. If it reports that "
        "objects already exist, this schema predates migrations: generate the "
        "missing revision with `alembic revision --autogenerate -m '...'`, "
        "review the generated file, then apply it."
    )


def prepare_database() -> None:
    """Bring the schema to ``head`` before the application serves traffic."""
    engine = get_engine()

    if settings.app_env == "testing":
        # The suite creates and drops its own schema; migrating would be slower
        # and would write an alembic_version table into a throwaway file.
        Base.metadata.create_all(bind=engine)
        return

    if not settings.auto_migrate:
        logger.info("AUTO_MIGRATE is disabled; checking the schema only")
        verify_schema()
        return

    from alembic import command

    config = _alembic_config()
    tables = set(inspect(engine).get_table_names())

    # A database created by create_all before migrations existed has the tables
    # but no alembic_version. Stamping is an assertion that the schema already
    # equals head, so verify it first rather than blessing a stale database.
    if tables and "alembic_version" not in tables and "users" in tables:
        verify_schema()
        logger.warning(
            "Database has application tables but no alembic_version. Schema "
            "matches the models, so stamping it as head."
        )
        command.stamp(config, "head")
    else:
        if not tables:
            logger.info("Empty database; applying migrations")
        command.upgrade(config, "head")
        verify_schema()

    logger.info("Database schema is up to date")
