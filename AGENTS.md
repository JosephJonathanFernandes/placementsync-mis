# PlacementSync — agent instructions

PlacementSync turns placement-cell emails into a verified placement register:
FastAPI + SQLAlchemy 2 + Pydantic v2 + Alembic backend, React 18 + TypeScript +
Vite + Tailwind frontend. Classification, extraction, and offer policy are
deterministic rules — never add an external AI/LLM API call.

## Repository map

- `backend/app/` — `api/routes/` (22 routers), `api/deps.py` (auth), `schemas/`,
  `models/`, `services/` (classification, extraction, Gmail, Excel, policy,
  notifications, reminders), `core/` (config, database, migrations, security).
- `backend/alembic/` — migrations; current head is `d4f2a8c1b6e9`.
- `backend/tests/` — pytest suite; `conftest.py` pins a SQLite test database.
- `frontend/src/` — `pages/` (18), `components/`, `services/api.ts` (all HTTP),
  `types/index.ts`, `hooks/`.
- `docs/architecture.md`, `docs/deployment.md`, `README.md` — design, deploy,
  and setup/phase history. `sample_emails/` — parser fixtures.
- `.github/workflows/ci.yml` — the authoritative checks.

## Commands (Windows PowerShell; run from the stated directory)

Backend — the repo-root venv is `.venv` (local Python 3.14; CI uses 3.12):

```powershell
cd backend
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
..\.venv\Scripts\python.exe -m pytest tests/ -q --no-header
```

- Local suite: `179 passed, 5 skipped`. The 5 live PostgreSQL tests need
  `TEST_DATABASE_URL` (CI value:
  `postgresql+psycopg2://placementsync:placementsync@localhost:5432/placementsync_test`),
  which makes all 184 run.
- Migrations: `..\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "..."`,
  `... -m alembic upgrade head`, `... -m alembic check`.
- Schema drift check:
  `..\.venv\Scripts\python.exe -c "from app.core.migrations import verify_schema; verify_schema()"`.

Frontend:

```powershell
cd frontend
npm install
npm run dev      # localhost:5173, proxies /api to 127.0.0.1:8000
npm run build    # tsc && vite build — the only type-check/lint gate
```

If PowerShell blocks `npm.ps1`, use `cmd /c "npm run build"`.

Docker (repo root, root `.env`): `docker compose up -d --build`.

## Non-negotiables

1. **Human verification gate.** Student submissions stay
   `PlacementRecord.approval_status = "pending"` and never appear in the
   register, Excel, or analytics until a placement officer approves them.
2. **Alembic owns the schema.** Never change a model without a revision; never
   rely on `create_all` outside tests; never hand-edit `alembic_version`.
3. **Audit state changes.** Register/offer/policy changes append an `AuditLog`
   row; hash chaining is automatic (details in
   `.agents/rules/database-migrations.md`).
4. **Rule-based only.** Classification, extraction, and one-offer policy are
   deterministic Python. No AI API, no model calls, no hardcoded secrets.
5. **Gmail is read-only.** Scope `gmail.readonly`; OAuth tokens encrypted via
   `app/core/security.py`; never request or store Gmail passwords.
6. **Respect roles.** Reuse `app/api/deps.py` dependencies (`CurrentUser`,
   `PlacementOfficerUser`, `AdminUser`, `StudentUserDep`, `AnyUser`); staff and
   student JWTs are not interchangeable.
7. **Keep claims true.** Test counts live in `README.md`,
   `docs/architecture.md`, and `docs/deployment.md`. Update them only after a
   real run, and distinguish local (179 + 5 skipped) from CI (184).

## Where to look next

- Multi-step procedures in `.agents/skills/`: `schema-migration`,
  `full-stack-feature`, `verification-policy-flow`, `verify-changes`.
- File-scoped constraints in `.agents/rules/`: `database-migrations`,
  `backend-api`, `frontend`, `security`. Antigravity loads these automatically;
  read the matching rule before editing that area.
- Read-only `reviewer` subagent: `.opencode/agents/reviewer.md` (OpenCode) and
  `.agents/agents/reviewer/agent.md` (Antigravity).
- OpenCode commands: `/verify`, `/review-staged`, `/new-migration`.
- Deep design: `docs/architecture.md`; deploy/migration runbook:
  `docs/deployment.md`.

## Environment gotchas

- Local `.env` is `backend/.env`; Docker Compose reads the repo-root `.env`.
- Vite answers on `localhost:5173` (IPv6), not `127.0.0.1:5173`.
- Unit tests use `TestClient` + SQLite + `create_all`; they do not exercise
  startup migration, TrustedHost/CORS, or live PostgreSQL paths. Smoke-test a
  real server for those.
- Long background shell commands can be killed by the harness timeout; run
  tests in the foreground and stop any dev server you start.
- Never commit `.env`, `*.db`, `exports/`, `logs/`, backups, or `node_modules`.
