"""Alembic migrations must build the same schema as the models.

This is the guard that makes migrations trustworthy: if a column is added to a
model without a revision, ``compare_metadata`` reports it and the suite fails.
Without it, ``create_all`` quietly creates the new column in development while
a deployed database keeps the old schema until something 500s.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

import app.models  # noqa: F401  (registers every table)
from app.models.base import Base

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = BACKEND_ROOT / "alembic.ini"


def _config(url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    return config


@pytest.fixture
def migrated_url(tmp_path) -> str:
    """A throwaway SQLite database with every migration applied."""
    url = f"sqlite:///{(tmp_path / 'migrated.db').as_posix()}"
    command.upgrade(_config(url), "head")
    return url


def test_migrations_create_every_table(migrated_url):
    engine = create_engine(migrated_url)
    try:
        existing = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    expected = {table.name for table in Base.metadata.sorted_tables}
    assert expected <= existing, f"migrations did not create: {expected - existing}"
    assert "alembic_version" in existing


def test_migrated_schema_matches_the_models(migrated_url):
    """The drift guard: a model change without a revision fails here."""
    engine = create_engine(migrated_url)
    try:
        with engine.connect() as connection:
            context = MigrationContext.configure(
                connection,
                opts={"compare_type": True, "compare_server_default": False},
            )
            diff = compare_metadata(context, Base.metadata)
    finally:
        engine.dispose()

    # Autogenerate output is a list of tuples; compare_type surfaces column
    # type changes as ('modify_type', schema, table, column, existing, new).
    assert diff == [], f"migrations are out of date with the models: {diff}"


def test_upgrade_is_idempotent(migrated_url):
    engine = create_engine(migrated_url)
    try:
        with engine.connect() as connection:
            before = connection.execute(
                text("select version_num from alembic_version")
            ).scalar()
    finally:
        engine.dispose()

    command.upgrade(_config(migrated_url), "head")

    engine = create_engine(migrated_url)
    try:
        with engine.connect() as connection:
            after = connection.execute(
                text("select version_num from alembic_version")
            ).scalar()
    finally:
        engine.dispose()

    assert after == before


def test_downgrade_to_base_removes_the_schema(migrated_url):
    """A migration without a working downgrade is a one-way door."""
    command.downgrade(_config(migrated_url), "base")

    engine = create_engine(migrated_url)
    try:
        remaining = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert remaining <= {"alembic_version"}, f"downgrade left tables behind: {remaining}"


def test_offline_mode_produces_sql_without_touching_a_database(tmp_path, capsys):
    url = f"sqlite:///{(tmp_path / 'offline.db').as_posix()}"
    config = _config(url)
    config.output_buffer = None

    command.upgrade(config, "head", sql=True)

    emitted = capsys.readouterr().out
    assert "CREATE TABLE companies" in emitted
    assert "CREATE TABLE placement_records" in emitted
    assert not (tmp_path / "offline.db").exists()


def test_legacy_create_all_database_is_stamped_not_rebuilt(tmp_path, monkeypatch):
    """A pre-Alembic database keeps its rows and gains a version stamp."""
    from app.core import migrations

    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    engine = create_engine(url)
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(
            text("insert into companies (name) values ('Kept Corp')")
        )
    engine.dispose()

    monkeypatch.setattr(migrations.settings, "database_url", url)
    monkeypatch.setattr(migrations.settings, "app_env", "development")
    monkeypatch.setattr(migrations.settings, "auto_migrate", True)

    from app.core import database

    monkeypatch.setattr(database, "_engine", None)
    monkeypatch.setattr(database, "_session_factory", None)

    migrations.prepare_database()

    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            version = connection.execute(
                text("select version_num from alembic_version")
            ).scalar()
            name = connection.execute(text("select name from companies")).scalar()
    finally:
        engine.dispose()
        database.reset_engine()

    assert version is not None
    assert name == "Kept Corp"


def test_missing_column_is_reported_rather_than_crashing_later(tmp_path, monkeypatch):
    """Drift is diagnosed at boot with an actionable message."""
    from app.core import migrations

    url = f"sqlite:///{(tmp_path / 'stale.db').as_posix()}"
    engine = create_engine(url)
    Base.metadata.create_all(bind=engine)
    # Simulate a database built before `package` existed on placement_records.
    with engine.begin() as connection:
        connection.execute(text("alter table placement_records drop column package"))
    engine.dispose()

    monkeypatch.setattr(migrations.settings, "database_url", url)

    from app.core import database

    monkeypatch.setattr(database, "_engine", None)
    monkeypatch.setattr(database, "_session_factory", None)

    try:
        problems = migrations.schema_drift()
        assert any("placement_records.package" in problem for problem in problems)

        with pytest.raises(RuntimeError, match="alembic upgrade head"):
            migrations.verify_schema()
    finally:
        database.reset_engine()
