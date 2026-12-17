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


def test_phase23_migration_backfills_the_audit_chain(tmp_path):
    """Existing audit rows are chained by the migration, not left unhashed."""
    from app.models.audit_log import GENESIS_HASH, compute_entry_hash

    url = f"sqlite:///{(tmp_path / 'backfill.db').as_posix()}"
    config = _config(url)

    # Stop at Phase 22, where audit_logs has no hash columns yet.
    command.upgrade(config, "633bd8952f2e")

    engine = create_engine(url)
    with engine.begin() as connection:
        for table, action, payload in (
            ("students", "update", '{"name": "Asha Rao"}'),
            ("placement_records", "approve", '{"company": "Acme Corp"}'),
            ("students", "update", '{"cgpa": 8.7}'),
        ):
            connection.execute(
                text(
                    "INSERT INTO audit_logs "
                    "(table_name, action, old_values, new_values, changed_by) "
                    "VALUES (:table_name, :action, '{}', :new_values, 'officer')"
                ),
                {"table_name": table, "action": action, "new_values": payload},
            )
    engine.dispose()

    command.upgrade(config, "head")

    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT table_name, record_id, action, old_values, new_values, "
                    "changed_by, prev_hash, entry_hash FROM audit_logs ORDER BY id"
                )
            ).fetchall()
    finally:
        engine.dispose()

    assert len(rows) == 3
    prev_hash = GENESIS_HASH
    for row in rows:
        expected = compute_entry_hash(
            table_name=row.table_name,
            record_id=row.record_id,
            action=row.action,
            old_values=row.old_values,
            new_values=row.new_values,
            changed_by=row.changed_by,
            prev_hash=prev_hash,
        )
        assert row.prev_hash == prev_hash
        assert row.entry_hash == expected
        prev_hash = expected


def test_phase24_migration_defaults_existing_records_to_offered(tmp_path):
    """Upgrading must not leave old placement records without a lifecycle."""
    url = f"sqlite:///{(tmp_path / 'offers.db').as_posix()}"
    config = _config(url)

    command.upgrade(config, "9d2b66ed5521")

    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO companies (id, name) VALUES (1, 'Acme')"))
        connection.execute(text("INSERT INTO students (id, name) VALUES (1, 'Asha')"))
        connection.execute(
            text(
                "INSERT INTO placement_records "
                "(id, student_id, company_id, status, approval_status) "
                "VALUES (1, 1, 1, 'Selected', 'approved')"
            )
        )
    engine.dispose()

    command.upgrade(config, "head")

    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT offer_status, offer_deadline, joining_date "
                    "FROM placement_records WHERE id = 1"
                )
            ).fetchone()
            policy_count = connection.execute(
                text("SELECT COUNT(*) FROM placement_policies")
            ).scalar()
    finally:
        engine.dispose()

    assert row.offer_status == "offered"
    assert row.offer_deadline is None
    assert row.joining_date is None
    # Default policy is off and is created lazily on first use.
    assert policy_count == 0

