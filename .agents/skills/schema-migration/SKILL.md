---
name: schema-migration
description: Create, review, and validate Alembic schema changes in PlacementSync when adding or editing models, tables, columns, indexes, or constraints. Use before committing anything under backend/app/models/ or backend/alembic/. Don't use for query-only edits, business logic that leaves the schema alone, or ad-hoc SQLite inspection.
---

# Schema migration workflow

`prepare_database()` runs at startup (`backend/app/main.py` lifespan): it applies
`alembic upgrade head`, then compares the live schema with the models and
refuses to boot on drift. Tests use `create_all` instead, so a missing revision
can pass the suite and still break a deployment — `tests/test_migrations.py`
exists to catch exactly that.

## 1. Change the model

- Edit `backend/app/models/*.py` using SQLAlchemy 2 `Mapped[...]` /
  `mapped_column`.
- New model: add the import to `backend/app/models/__init__.py`; otherwise
  autogenerate and `verify_schema()` cannot see it.
- New non-nullable column on an existing table: give it a `server_default`, or
  add it nullable, backfill, then tighten. Existing rows must survive.
- Keep types portable across SQLite and PostgreSQL; avoid dialect-only DDL.

## 2. Generate the revision

From `backend/` with the repo-root venv:

```powershell
..\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "add student linkedin url"
```

The file lands in `backend/alembic/versions/` as
`YYYYMMDD_<rev>_<slug>.py`. **Read it before applying it.**

Check:

- the expected `op.add_column` / `create_table` / index operations are present,
  and nothing unrelated was detected;
- `downgrade()` actually reverses `upgrade()`;
- data backfills are explicit Python in the migration;
- new defaults use `server_default` where existing rows matter. Precedents:
  `20261217_9d2b66ed5521_...` (audit backfill) and
  `20261217_b7c1e4a92f30_...` (`offer_status` default).

SQLite cannot `ALTER COLUMN`; `alembic/env.py` enables `render_as_batch`, so
operations are wrapped automatically. Don't disable it.

## 3. Apply and round-trip

```powershell
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m alembic downgrade -1
..\.venv\Scripts\python.exe -m alembic upgrade head
```

CI runs the stronger `upgrade head → downgrade base → upgrade head` against
PostgreSQL. Run that for non-trivial revisions.

## 4. Prove schema and models agree

```powershell
..\.venv\Scripts\python.exe -c "from app.core.migrations import verify_schema; verify_schema(); print('schema matches models')"
..\.venv\Scripts\python.exe -m alembic check
```

## 5. Test and document

```powershell
..\.venv\Scripts\python.exe -m pytest tests/test_migrations.py -q
..\.venv\Scripts\python.exe -m pytest tests/ -q --no-header
```

- Add a migration test for non-obvious data behavior (backfills, defaults,
  renames), following `tests/test_migrations.py`.
- Add the revision to the table under "Schema migrations" in
  `docs/deployment.md`.
- If the suite count changed, update every stated count — see the
  `verify-changes` skill.

## Never

- Never edit an already-applied revision or stamp a database at `head` to hide
  drift.
- Never drop or rename a column in one deployment; use expand-and-contract.
