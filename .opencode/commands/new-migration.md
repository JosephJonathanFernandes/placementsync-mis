---
description: Create and verify an Alembic revision for pending model changes
---

Follow the `schema-migration` skill (`.agents/skills/schema-migration/SKILL.md`).

Use `$ARGUMENTS` as the revision message; if it is empty, ask for a short slug
first.

From `backend/`:

1. `..\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "<message>"`
2. Read the generated file in `backend/alembic/versions/` and check the
   operations, defaults/backfill, and `downgrade()`.
3. `..\.venv\Scripts\python.exe -m alembic upgrade head`
4. `..\.venv\Scripts\python.exe -m pytest tests/test_migrations.py -q`
5. `..\.venv\Scripts\python.exe -m alembic check`

Report the revision id and file, any operations you removed or corrected, and
the test result. Do not invent schema changes that are not in the models.
