# Deployment Guide

PlacementSync can be deployed in three ways:

1. **Docker Compose** (recommended) — full stack with PostgreSQL
2. **Manual** — Python backend + Node frontend on a server
3. **Cloud** — deploy to any platform that supports Docker

## Option 1: Docker Compose (Recommended)

### Prerequisites
- Docker and Docker Compose v2

### Steps

```bash
# Clone the repo
git clone https://github.com/JosephJonathanFernandes/placementsync-mis.git
cd placementsync-mis

# Configure environment — this file must sit at the REPO ROOT, because that is
# where docker-compose.yml looks for it.
cp .env.example .env

# Generate a real secret (paste the output into SECRET_KEY in .env)
python -c "import secrets; print(secrets.token_urlsafe(48))"

# Start all services
docker compose up -d --build

# Verify
curl http://localhost/health          # through nginx
curl http://localhost:8000/health     # directly against the backend
```

Open `http://localhost` for the app. The first account you register becomes the
admin; there is no seeded default password.

### Services
| Service | Port | Description |
|---------|------|-------------|
| Frontend | 80 | React app + nginx. Proxies `/api`, `/health`, `/docs` to the backend |
| Backend | 8000 | FastAPI API (also reachable directly at `:8000`) |
| Database | 5432 | PostgreSQL 15 |

The frontend container is the entry point, not a separate static host. Its
`frontend/nginx.conf` does two things that matter:

- **`/api/` is proxied to `http://backend:8000`**, including the WebSocket
  upgrade headers for `/api/notifications/ws`. Without this every `fetch` in the
  SPA would 404 against nginx's static root, and live notifications would never
  connect.
- **Unknown paths fall back to `index.html`**, so a hard refresh on
  `/student`, `/analytics` or `/verification` loads the SPA instead of an nginx
  404.

`docker-compose.yml` sets `DATABASE_URL` for the backend service explicitly, so
the SQLite default in `.env.example` is overridden with the Postgres URL inside
Compose. Running the backend outside Docker keeps whatever is in `.env`.

### Stopping
```bash
docker compose down          # keep data
docker compose down -v       # also delete the database volume
```

### Where the files live

`exports/` (Excel register, offer letters) and `logs/` are **named Docker
volumes**, not bind mounts. Bind mounts from a Windows or macOS host are owned by
a different uid than the non-root `placementsync` container user, which made the
first Excel write fail with `Permission denied`. Named volumes are owned by the
container user, and you retrieve files with:

```bash
# Excel register
docker compose cp backend:/app/exports/placement_register.xlsx .

# A specific offer letter
docker compose cp backend:/app/exports/offer_letters/<file>.pdf .
```

In practice the register is easier to pull through the app itself:
`GET /api/excel/export`, or the **Export to Excel** button on the Register page.

### Backing up data
The PostgreSQL data is stored in the `placementsync-db-data` volume. To back it
up:

```bash
docker run --rm \
  -v placementsync-db-data:/source \
  -v "$(pwd)":/backup \
  alpine tar czf /backup/db-backup.tar.gz -C /source .
```

The app also has its own `POST /api/backup/database` and
`POST /api/backup/excel` endpoints (SQLite backup only — for PostgreSQL use
`pg_dump` or the volume archive above).

## Option 2: Manual Deployment

### Backend

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# The template lives at the repo root, the file the app reads lives in backend/.
cp ../.env.example .env
# Edit .env: set SECRET_KEY, APP_ENV=production, DEBUG=false,
# plus GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET if Gmail is used.

.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

On Linux/macOS the same commands work with `python -m venv .venv` and
`.venv/bin/python`.

`SECRET_KEY` behaviour, because it differs by environment:

| Environment | `SECRET_KEY` set to the placeholder |
|-------------|--------------------------------------|
| `APP_ENV=development` | Startup logs a warning and generates an ephemeral key. Works, but every restart invalidates existing sessions. |
| `APP_ENV=production` | Startup **fails** with `Configuration validation failed: SECRET_KEY must be set to a secure value`. |

Production also requires `DEBUG=false` and non-empty Gmail credentials to be
configured, so a half-configured deployment fails fast instead of at the first
email fetch.

For production, use a process manager (systemd, supervisor) and an ASGI server:

```bash
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app -b 0.0.0.0:8000
```

Background Gmail polling runs inside the API process (APScheduler). Only users
with `polling_enabled` **and** an active stored Gmail credential get a polling
job, each at their own `poll_interval_minutes`. If you scale to multiple workers,
run the scheduler in exactly one of them — otherwise every worker polls the same
mailbox.

### Frontend

```bash
cd frontend
npm ci
npm run build
```

Serve `dist/` with nginx using `frontend/nginx.conf` as the template. If you use
a different reverse proxy, reproduce both behaviours from Option 1: proxy `/api`
(including the WebSocket upgrade) to the backend and rewrite unknown paths to
`index.html`.

The notification socket URL is resolved at runtime:

| Situation | URL used |
|-----------|----------|
| HTTPS page | `wss://<current host>/api/notifications/ws` |
| `vite dev` on port 5173 | `ws://localhost:8000/...` (override host with `VITE_DEV_API_HOST`) |
| `VITE_WS_URL` set | that origin wins |

### Database (PostgreSQL)

If using PostgreSQL instead of SQLite:

1. Create a PostgreSQL database and user
2. Set `DATABASE_URL=postgresql+psycopg2://user:password@host:5432/dbname` in `.env`
3. Start the app — pending migrations are applied on boot (see below)

## Schema migrations

The schema is managed by **Alembic**, from `backend/alembic/`. Application startup
runs `upgrade head` so a deployment never boots against a schema it does not
understand.

```bash
cd backend

# apply everything that is pending (this is what startup does)
alembic upgrade head

# what would run, without running it
alembic upgrade head --sql

# roll one revision back
alembic downgrade -1

# after changing a model: generate a revision, then READ IT before applying
alembic revision --autogenerate -m "add student linkedin url"
alembic upgrade head
```

Set `AUTO_MIGRATE=false` when several workers start at once and you would rather
run `alembic upgrade head` yourself before starting them — concurrent `upgrade`
runs are the one situation where automatic migration at boot is a bad idea.

Current revisions:

| Revision | Change |
|----------|--------|
| `633bd8952f2e` | Initial schema (all tables) |
| `9d2b66ed5521` | Phase 23: roster master fields on `students`; `prev_hash`/`entry_hash` on `audit_logs` with a backfill for existing audit rows |
| `b7c1e4a92f30` | Phase 24: `placement_policies` singleton table; offer lifecycle columns on `placement_records` (`offer_status` defaults to `offered` for existing rows) |
| `d4f2a8c1b6e9` | Phase 26: `notifications` table (single-recipient check constraint, unique `dedupe_key`, inbox indexes) |

Notes on the Phase 23 revision:

- `alembic upgrade head --sql` (offline mode) cannot reflect a live SQLite table
  or read existing rows, so the revision emits plain `ALTER` statements and
  skips the hash backfill in that mode. Run the upgrade online to backfill; a
  database upgraded online verifies cleanly at `GET /api/audit/verify`.
- If the backfill is ever skipped on an existing database, the pre-existing
  rows have `NULL` hashes and `/api/audit/verify` reports the first such row as
  invalid with an explanation rather than silently passing.
- The `is_active` column uses `sa.true()` (renders `1` on SQLite and `true` on
  PostgreSQL); do not hand-edit it back to `text("1")`.

Notes on the Phase 24 revision:

- The new `offer_status` column has `server_default="offered"`, so existing
  placement records are valid immediately after `upgrade head`; no backfill step
  is required.
- `placement_policies` is created empty. The singleton row is inserted lazily
  with `one_offer_policy = false` the first time the policy is read or
  evaluated, so an upgrade never changes existing behaviour until an officer
  enables the policy.
- The revision uses batch mode on SQLite (`recreate="never"` in offline SQL), so
  `alembic upgrade head --sql` remains usable for reviewing the DDL.

Phase 25 (policy-aware verification, student policy preview, dashboard command
center, responsive navigation) added **no migration**; it was a code-only
upgrade from `b7c1e4a92f30`.

Phase 26 (persistent notifications and deadline reminders) adds
`d4f2a8c1b6e9`, which creates the `notifications` table. There is no backfill;
existing rows are untouched. Deploy the backend (which runs `alembic upgrade
head` on startup when `AUTO_MIGRATE=true`, or run it yourself) and rebuild the
frontend (`npm run build`). The reminder scanner starts automatically after
migration; set `REMINDERS_ENABLED=false` to deploy without it.

Phase 27 (register corrections, drive lifecycle/withdrawal and inbox controls)
adds **no migration**; it is a code-only upgrade from `d4f2a8c1b6e9`. Deploy
the backend and rebuild the frontend (`npm run build`). No data changes or
backfill are needed.

### Existing databases (created before migrations existed)

A database created by the old `create_all` path has all the tables but no
`alembic_version`. On startup PlacementSync compares it against the models:

- **matches** → it is stamped as `head`, rows untouched, no downtime;
- **does not match** → startup **fails** with the offending columns listed,
  instead of serving requests that would 500 later on a missing column.

The failure looks like this, and the fix is a reviewed migration:

```
RuntimeError: The database schema does not match the models:
  - column placement_records.package is missing

Run `alembic upgrade head` ... If it reports that objects already exist, this
schema predates migrations: generate the missing revision with
`alembic revision --autogenerate -m '...'`, review the generated file, then apply it.
```

`tests/test_migrations.py` enforces the part that rots: it applies every
migration to an empty database and diffs the result against the models with
`compare_metadata`. If someone adds a column and forgets the revision, the suite
fails — which is exactly how this class of bug used to reach production.

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SECRET_KEY` | In production | `change-me-in-production` | App secret key (JWT signing + token encryption). Dev: auto-generated ephemeral key. |
| `APP_ENV` | No | `development` | `development` or `production` |
| `DEBUG` | No | `true` | Debug mode (must be `false` in production) |
| `DATABASE_URL` | No | `sqlite:///./placement_sync.db` | Database connection string |
| `AUTO_MIGRATE` | No | `true` | Apply pending Alembic migrations at startup. Set `false` with multiple workers if you migrate separately. |
| `EXCEL_FILE_PATH` | No | `./exports/placement_register.xlsx` | Path to Excel register |
| `ACADEMIC_YEAR` | No | `2024-25` | Current academic year |
| `GOOGLE_CLIENT_ID` | Gmail only | — | Google OAuth client ID (required in production) |
| `GOOGLE_CLIENT_SECRET` | Gmail only | — | Google OAuth client secret (required in production) |
| `GOOGLE_REDIRECT_URI` | No | `http://localhost:8000/api/auth/gmail/callback` | OAuth redirect URI |
| `FRONTEND_URL` | No | `http://localhost:5173` | Frontend URL for OAuth redirects |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_USE_TLS` | No | empty / `587` / — / — / `true` | Outbound selection/offer notifications |
| `REMINDERS_ENABLED` | No | `true` | Run the daily offer/drive deadline reminder scanner (and its immediate startup scan) |
| `REMINDER_HOUR` | No | `8` | Local server hour (0–23) of the daily reminder scan |
| `REMINDER_MINUTE` | No | `0` | Minute (0–59) of the daily reminder scan |
| `LOG_LEVEL` | No | `INFO` | Logging level |
| `LOG_FILE` | No | `./logs/placement_sync.log` | Log file path |

Changing `SECRET_KEY` invalidates every issued JWT **and** makes previously
stored Gmail tokens undecryptable (the Fernet key is derived from it). Re-connect
Gmail after rotating it.

## Security Checklist

- [ ] Set `SECRET_KEY` to a generated value (not the placeholder)
- [ ] Set `APP_ENV=production` and `DEBUG=false`
- [ ] Use HTTPS in production (TLS at the reverse proxy; the socket then uses `wss`)
- [ ] Restrict CORS origins in `app/main.py`
- [ ] Change the PostgreSQL password in `docker-compose.yml` (the defaults are `placementsync`)
- [ ] Keep `5432` and `8000` off the public internet; expose only `80`/`443`
- [ ] Verify each student account in **Verification → Student accounts** before they submit
- [ ] Review what `/stats` publishes (`GET /api/public/placement-stats` is unauthenticated and includes recruiter company names)
- [ ] Copy the audit head hash from **Audit Log** to storage outside the database after each reporting period, so truncation of the newest audit rows is detectable
- [ ] Never commit `.env` — it is gitignored

## CI/CD

GitHub Actions runs on every push to `main`:

- **Backend**: installs dependencies, applies every migration to the PostgreSQL
  service, downgrades back to base, re-applies, asserts the result matches the
  models, then runs the **184** tests — the 179-test SQLite suite plus 5 live
  PostgreSQL checks against `postgres:15-alpine` (`TEST_DATABASE_URL`)
- **Frontend**: installs dependencies, runs `tsc` type-check and a production build

The suite includes `tests/test_startup.py`, which boots the app through its real
lifespan. That matters because `TestClient(app)` used without a context manager
skips startup handlers — a missing import in the startup path once passed every
test while `uvicorn app.main:app` refused to boot.

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Backend exits with `Configuration validation failed` | In production, `SECRET_KEY` (and Gmail credentials) must be set explicitly. Generate a key with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| Sessions stop working after a restart | `SECRET_KEY` is the placeholder, so a new ephemeral key was generated. Set it in `.env`. |
| Database connection failed | Ensure PostgreSQL is running; check `DATABASE_URL` credentials |
| `Permission denied` writing the Excel register in Docker | The container runs as non-root. Use the named volumes in `docker-compose.yml` rather than bind-mounting `./exports`. |
| Refreshing `/student`, `/analytics` or `/stats` returns 404 | The proxy has no SPA fallback. Use `frontend/nginx.conf` (`try_files $uri $uri/ /index.html`). |
| Audit verify reports `Entry has no chain hash` for old rows | The database was upgraded offline or rows were inserted outside the app. Upgrade online via `alembic upgrade head` to backfill, or investigate the raw insert. |
| Audit verify reports a broken link at an entry | An audit row was edited, deleted, reordered or inserted after it was written (`prev_hash` or content mismatch). Restore from a known-good backup. |
| Roster import returns 403 | Only `admin` and `placement_officer` may import or edit the roster; `viewer` accounts are read-only. |
| Frontend loads but every request 404s | `/api` is not proxied to the backend. Compose handles this via nginx; for a manual deploy add the proxy block. |
| Notifications never connect | The socket URL is derived from the page origin. Behind a proxy, forward `Upgrade`/`Connection` headers, or set `VITE_WS_URL`. |
| OAuth fails | Verify `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and that the redirect URI matches Google Cloud Console exactly |
| Gmail tokens stopped decrypting | `SECRET_KEY` was rotated. Re-connect the Gmail account. |
| `docker compose up` shows a healthy frontend but empty data | The backend healthcheck gates nothing; check `docker compose logs backend` for migration/DB errors. |
| Startup fails with `The database schema does not match the models` | The database is behind the code. Run `alembic upgrade head`; for a pre-migration database, generate and review a revision first (see "Schema migrations"). |
| `alembic upgrade head` says a table already exists | The database predates migrations. Startup handles this by comparing the schema and stamping only if it matches; from the CLI, verify with `python -c "from app.core.migrations import verify_schema; verify_schema()"` before stamping manually. |
| Revisions behave differently on SQLite and PostgreSQL | Batch mode is enabled automatically for SQLite (`render_as_batch`), so `ALTER`-style changes are rewritten. Always run migrations against the engine you deploy. |

## Support

Open an issue on GitHub for bugs or feature requests.
