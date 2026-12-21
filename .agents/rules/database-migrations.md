---
trigger: glob
globs: "backend/app/models/**, backend/alembic/**, backend/app/core/migrations.py, backend/app/core/database.py"
description: "Alembic owns the PlacementSync schema; models and migrations must stay in lockstep."
---

# Database and migration rules

- Alembic is the only schema mechanism in real deployments: `prepare_database()`
  runs `upgrade head` at startup. `create_all` is allowed only in tests
  (`APP_ENV=testing`).
- Every model change needs a matching revision. Never edit an applied revision,
  never stamp a database at `head`, and never delete a revision that shipped.
- New non-nullable columns on existing tables need `server_default` (and an
  explicit backfill where values are derived). Precedents:
  `20261217_9d2b66ed5521_...` (audit backfill) and
  `20261217_b7c1e4a92f30_...` (`offer_status` default).
- Write a real `downgrade()`. CI runs `upgrade head → downgrade base →
  upgrade head`, then `verify_schema()` and `alembic check`.
- Keep column types portable across SQLite and PostgreSQL. SQLite batch mode is
  configured in `alembic/env.py` (`render_as_batch`); don't disable it.
- Export new models in `app/models/__init__.py`, or autogenerate and
  `verify_schema()` will not see them.
- Never set `audit_logs.prev_hash` / `entry_hash` manually; the `before_flush`
  listener in `app/models/audit_log.py` chains every new row.
- Update the revision table under "Schema migrations" in `docs/deployment.md`.
- Use the `schema-migration` skill for the full procedure.
