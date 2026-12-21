---
name: verify-changes
description: Run PlacementSync's verification ritual after code changes — backend pytest, optional live PostgreSQL checks, frontend type-check/build, and a live smoke test on isolated ports. Use before committing, pushing, or declaring a phase complete. Don't use for read-only questions or docs-only edits with no code change.
---

# Verify changes before commit

Never report work as done from reading code alone. PlacementSync has had bugs the
unit suite could not see (startup, live PostgreSQL, WebSocket, login), so
verification includes a real server.

## 1. Backend suite

From `backend/`, using the repo-root venv:

```powershell
..\.venv\Scripts\python.exe -m pytest tests/ -q --no-header
```

- Expected locally: `169 passed, 5 skipped` (live PostgreSQL tests skip).
- To run all 174, point both URLs at a real PostgreSQL 15 test database:
  `DATABASE_URL` and `TEST_DATABASE_URL` =
  `postgresql+psycopg2://placementsync:placementsync@localhost:5432/placementsync_test`.
- Run the focused test file while iterating, then the full suite.

## 2. Schema checks (when models/alembic changed)

```powershell
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m alembic downgrade base
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -c "from app.core.migrations import verify_schema; verify_schema(); print('schema matches models')"
..\.venv\Scripts\python.exe -m alembic check
```

CI runs exactly this sequence against PostgreSQL. Use the `schema-migration`
skill to author the revision.

## 3. Frontend build

From `frontend/`:

```powershell
cmd /c "npm run build"
```

`build` is `tsc && vite build`; there is no lint or frontend test script. Treat
any TypeScript error as a failure. `npm run dev` alone does not type-check.

## 4. Live smoke test

Unit tests use `TestClient`, SQLite, and `create_all`; they skip startup
migration, TrustedHost/CORS, live PostgreSQL, and real WebSocket paths.

- Start the backend on an isolated port with a throwaway database. From
  `backend/`, set `DATABASE_URL=sqlite:///./.smoke.db`, then
  `..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8019`.
  Check `/health`, then exercise the changed endpoints (Swagger at `/docs` or the
  UI).
- Start Vite from `frontend/` with `.\node_modules\.bin\vite.cmd --port 5174`.
  Open `http://localhost:5174`, not `127.0.0.1` (Vite binds IPv6 localhost).
- The dev proxy targets `127.0.0.1:8000`. To smoke-test another backend port,
  temporarily point `vite.config.ts` at it and revert before committing.
- For the verification flow, walk it end to end: student submit → officer
  approve (and override) / reject → register, offers, audit chain, notification
  bell.
- Stop every server you started, delete throwaway `.smoke.db` / logs / exports,
  and confirm `git status` shows only intended changes.

## 5. Truthfulness and docs

- Test counts appear in `README.md` (badge, stack table, tree, test section,
  phase log), `docs/architecture.md` ("Total: 174 tests"), and
  `docs/deployment.md` (revision table). Update them only after a real run and
  keep "169 local / 174 CI" honest.
- Update `README.md` for user-visible behavior and `docs/architecture.md` for
  design/invariants; update `docs/deployment.md` for migrations or deployment.
- API docs are generated from the routes; don't hand-write OpenAPI.

## 6. Commit and push

- Commit from the repo root in the existing style (`Phase N: ...`, `Fix ...`).
- Push to `main` and confirm `.github/workflows/ci.yml` passes both jobs
  (backend: migrations + pytest; frontend: `npm ci` + build).
- Never commit `.env`, databases, `exports/`, `logs/`, backups, or
  `node_modules`; check `git status` and `.gitignore`.
