"""PostgreSQL compatibility.

Two layers, because they fail for different reasons:

1. **DDL compilation** runs everywhere. Every table must produce valid
   ``CREATE TABLE`` for the PostgreSQL dialect, which catches column types
   SQLite tolerates but Postgres does not.

2. **Live execution** runs only when ``TEST_DATABASE_URL`` points at a real
   PostgreSQL server (CI sets it). The rest of the suite is pinned to SQLite by
   ``conftest``, so the PostgreSQL service in CI would otherwise sit unused
   while the workflow claimed to test against it.

The analytics and drive-ordering queries are the ones worth running live: they
were rewritten to be portable after the SQLite-only versions (``strftime``,
``func.cast``) broke on Postgres.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.models.base import Base

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


def test_every_table_compiles_for_the_postgresql_dialect():
    dialect = postgresql.dialect()
    assert len(Base.metadata.tables) >= 20

    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert f"CREATE TABLE {table.name}" in ddl


def test_timestamp_columns_are_not_sqlite_specific():
    """Postgres needs TYPE TIMESTAMP; a bare str column would be TEXT."""
    dialect = postgresql.dialect()
    ddl = str(CreateTable(Base.metadata.tables["placement_records"]).compile(dialect=dialect))
    assert "TIMESTAMP" in ddl.upper()


needs_postgres = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="set TEST_DATABASE_URL to run the live PostgreSQL checks",
)


def test_ci_never_silently_skips_the_postgres_checks():
    """The workflow used to declare a PostgreSQL service it never contacted.

    If CI is running, TEST_DATABASE_URL must be present — otherwise the live
    checks skip and the job goes green without testing PostgreSQL at all.
    """
    if os.environ.get("CI"):
        assert TEST_DATABASE_URL, (
            "CI must set TEST_DATABASE_URL to the PostgreSQL service, or the "
            "live compatibility checks silently skip"
        )


class TestLivePostgres:
    @pytest.fixture(autouse=True)
    def schema(self):
        """Create the real schema on PostgreSQL, then remove it afterwards.

        Function-scoped on purpose: the seeded rows are committed, so a shared
        schema would leak them into the next test (the second insert of
        "Acme Corp" violates the unique index).

        No skip on connection failure: if ``TEST_DATABASE_URL`` is set, the
        intent is to test against it, so an unreachable server is a failure.
        """
        engine = create_engine(TEST_DATABASE_URL, future=True)
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        try:
            yield engine
        finally:
            Base.metadata.drop_all(engine)
            engine.dispose()

    @pytest.fixture
    def db(self, schema):
        Session = sessionmaker(bind=schema, autoflush=False, autocommit=False)
        session = Session()
        try:
            yield session
        finally:
            session.rollback()
            session.close()

    @pytest.fixture
    def seeded(self, db):
        from app.models.company import Company
        from app.models.placement_record import PlacementRecord
        from app.models.student import Student

        company = Company(name="Acme Corp")
        student = Student(name="Asha Rao", registration_number="1RV21CS001", branch="CSE")
        db.add_all([company, student])
        db.commit()

        db.add(
            PlacementRecord(
                student_id=student.id,
                company_id=company.id,
                job_role="Software Engineer",
                package="12 LPA",
                status="Selected",
                approval_status="approved",
                selection_date=datetime.now(timezone.utc),
            )
        )
        db.commit()
        return db

    @needs_postgres
    def test_schema_round_trips(self, schema):
        from sqlalchemy import text

        with schema.connect() as connection:
            assert connection.execute(text("select 1")).scalar() == 1

    @needs_postgres
    def test_analytics_aggregates_on_postgres(self, seeded):
        from app.services.analytics_service import AnalyticsService

        stats = AnalyticsService.get_dashboard_stats(seeded)

        assert stats["total_placements"] == 1
        assert stats["unique_students_placed"] == 1
        assert stats["total_companies"] == 1
        assert stats["average_package"] == 12.0
        assert stats["highest_package"] == 12.0

    @needs_postgres
    def test_trends_bucket_in_python_not_in_sql(self, seeded):
        """Regression: this used strftime()/date_trunc(), which is dialect-locked."""
        from app.services.analytics_service import AnalyticsService

        trends = AnalyticsService.get_placement_trends(seeded, months=12)

        assert len(trends["labels"]) == len(trends["values"])
        assert sum(trends["values"]) == 1

    @needs_postgres
    def test_package_bands_and_funnel(self, seeded):
        from app.services.analytics_service import AnalyticsService

        bands = AnalyticsService.get_package_distribution(seeded)
        assert sum(bands.values()) == 1

        funnel = AnalyticsService.get_funnel(seeded)
        assert funnel["submissions"]["approved"] == 1

    @needs_postgres
    def test_drives_order_with_nulls_last(self, db):
        """Regression: `.order_by(drive_date.asc())` put NULLs first on SQLite
        and last on Postgres, so the "next drive" differed by database."""
        from app.models.drive import PlacementDrive

        db.add_all(
            [
                PlacementDrive(company_name="No Date Ltd", status="scheduled"),
                PlacementDrive(
                    company_name="Dated Inc",
                    status="scheduled",
                    drive_date=datetime.now(timezone.utc) + timedelta(days=7),
                ),
            ]
        )
        db.commit()

        drives = (
            db.query(PlacementDrive)
            .order_by(PlacementDrive.drive_date.asc().nulls_last())
            .all()
        )

        assert [drive.company_name for drive in drives] == ["Dated Inc", "No Date Ltd"]
