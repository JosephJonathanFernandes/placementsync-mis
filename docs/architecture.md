# PlacementSync — Architecture (Phases 1–26)

## Overview

PlacementSync is a full-stack application that extracts student placement
information from placement-coordinator emails and maintains a verified placement
register. Phase 1 delivers the MVP: manual `.eml` upload, rule-based extraction,
human verification, SQLite storage, and Excel export. Phase 2 adds Gmail OAuth
and automatic email fetching. Phase 3 adds PDF/DOCX attachment processing.

Phases 4–10 harden the platform (analytics, audit, backup, Docker, auth/RBAC,
scheduler, WebSocket notifications, PDF reports). Phases 11–21 add the
student-facing half: a self-service portal whose submissions must pass an
officer verification queue before they touch the register.

## Tech stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2.0, SQLite |
| Validation | Pydantic 2 |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Email parsing | Python stdlib `email`, BeautifulSoup 4 |
| PDF extraction | pdfplumber (with PyPDF2 fallback) |
| DOCX extraction | python-docx |
| Excel | pandas, openpyxl |
| Gmail API | google-api-python-client, google-auth, google-auth-oauthlib |
| Security | cryptography (Fernet for token encryption at rest) |
| Tests | pytest, pytest-asyncio, httpx |

## Module map (backend)

- `app/core/config.py` — environment-based settings (pydantic-settings)
- `app/core/database.py` — SQLAlchemy engine/session; `create_all()` builds
  all tables. Swapping SQLite for PostgreSQL requires only `DATABASE_URL`.
- `app/core/logging.py` — structured logging to stdout and optional file
- `app/models/` — `Student`, `Company`, `PlacementRecord`, `Email`,
  `ExtractionResult`, `AuditLog`, `Notification` and the portal/drive models
- `app/services/notification_service/` — `service.py` (in-memory WebSocket
  manager and event helpers) and `store.py` (durable inbox writes, staff fan-out,
  student targeting, read state)
- `app/services/reminder_service.py` — deduplicated offer/drive deadline scan
- `app/services/drive_eligibility.py` — eligibility rules shared by drive
  applications and reminder targeting
- `app/schemas/` — Pydantic v2 schemas for API requests/responses
- `app/services/email_service/parser.py` — `.eml` parsing (Subject, From,
  Date, text/plain + text/html bodies, attachments list)
- `app/services/classification_service/classifier.py` — keyword/rule-based
  email classification (offline, no AI)
- `app/services/extraction_service/engine.py` — deterministic extraction of
  company, students, role, CTC, date, status; line-aware, with confidence
  scoring, missing-field reporting, and warnings
- `app/services/excel_service/generator.py` — append-only `.xlsx` register with
  duplicate avoidance
- `app/api/routes/` — FastAPI endpoints: emails, extraction (run/pending/
  approve/reject), records, excel (export/download), stats

## Database schema

- **students(id, name, registration_number UNIQUE, branch, timestamps)**
- **companies(id, name UNIQUE, timestamps)**
- **placement_records(id, student_id, company_id, job_role, package,
  selection_date, status, approval_status, email_id, extraction_result_id,
  timestamps)** — unique constraint on (student_id, company_id, job_role)
  prevents duplicate records; a student may hold multiple offers from different
  companies.
- **emails(id, email_id UNIQUE, subject, sender, body_text, body_html, source,
  received_at, timestamps)**
- **extraction_results(id, email_id, company_name, confidence, review_status,
  extracted_students JSON, raw_extraction JSON, missing_fields JSON, warnings
  JSON, timestamps)**
- **audit_logs(id, table_name, record_id, action, old_values JSON,
  new_values JSON, changed_by, timestamps)**
- **notifications(id, recipient_user_id, recipient_student_id, audience,
  category, event_type, title, message, link, severity, is_read, read_at,
  dedupe_key UNIQUE, timestamps)** — exactly one recipient per row (check
  constraint), cascade-deleted with that recipient; indexes on both recipient
  columns, audience and `is_read`.

## Extraction engine design

The engine is intentionally deterministic and auditable:

1. Signature/disclaimer tail is stripped at line-anchored markers
   (`--`, `Regards`, `Placement Cell`, …).
2. Body is processed **line by line** so fields do not bleed across lines.
3. A stateful scanner opens a student record at each `Name:` line and attaches
   subsequent `Reg No`, `Branch`, `Role`, `CTC` lines until the next name.
4. Bullet/numbered lines are parsed for `Name (Reg, Branch) - Role - Package`.
5. HTML tables are mapped by header row (Student Name, Reg No, Branch, Role,
   CTC).
6. Token-level fallback catches names in selection-context lines, but skips
   sentence-style announcements and company/role-looking tokens to avoid false
   positives.

Missing fields are reported, never invented. Names appearing only in
congratulations messages are not treated as selected students. Each extracted
record references its source email.

## Classification rules (Module B)

Categories: `selection_announcement`, `shortlisting_announcement`,
`interview_notification`, `offer_letter_announcement`, `general_placement`,
`unrelated`. Shortlist keywords take priority unless strong selection signals
are present, so shortlisted candidates are never confused with selected ones.
Only `selection_announcement` (and `offer_letter_announcement`, status
`Offered`) records enter the approval workflow; shortlisting results can only
be rejected.

## Human verification (Module D)

Review interface shows: original email, extracted students, company, confidence,
missing fields, and warnings. Actions: approve, edit, reject. Approval runs in
a database transaction: students and companies are looked up/created, placement
records inserted, the extraction result marked approved, and an audit log entry
written. Rejection marks the result rejected and audits it.

## Excel automation (Module F)

`exports/placement_register.xlsx` with columns:
Sr. No., Student Name, Registration No., Branch, Company, Role, CTC, Date,
Status.

The register is append-only: approved records are added without overwriting
existing rows; duplicates (same student + company + role) are skipped; existing
data is never destroyed without explicit `overwrite` confirmation.

## Security

- No Gmail passwords are ever requested.
- No OAuth credentials or API keys are hardcoded.
- Only read-only Gmail scopes (Phase 2).
- Configuration via environment variables; `.env.example` provided, `.env`
  gitignored.

## Frontend

Single-page React app with React Router. Pages: Dashboard, Email Inbox (with
.eml upload), Review Queue (verification + edit + approve/reject), Placement
Register (searchable table + Excel export), Settings. Axios client proxies
`/api` to the FastAPI backend during development.

## Phase 2 — Gmail OAuth and email fetching

### OAuth 2.0 flow

1. **`GET /api/auth/gmail/authorize`** — generates a Google OAuth consent URL
   with `access_type=offline` and `prompt=consent` to ensure a refresh token is
   issued. A short-lived CSRF state token is generated and stored in memory.
2. **User consent** — the frontend redirects the user to Google. The user grants
   the `gmail.readonly` scope only.
3. **`GET /api/auth/gmail/callback`** — Google redirects here with an
   authorization code. The backend verifies the state token, exchanges the code
   for access/refresh tokens via `google-auth-oauthlib`, and stores them
   **encrypted at rest** (Fernet, key derived from `SECRET_KEY`). The backend
   then redirects to the frontend settings page.
4. **`GET /api/auth/gmail/status`** / **`POST /api/auth/gmail/disconnect`** —
   check connection or delete stored credentials.

### Gmail API client (`app/services/gmail_service/client.py`)

- All access uses the `gmail.readonly` scope — the app never sends, deletes, or
  modifies emails.
- Access tokens are automatically refreshed using the stored refresh token via
  `google.auth.transport.requests.Request`.
- `list_messages()` — Gmail `users().messages().list()` with a search query
  (e.g. `selected OR congratulations OR placement ...`), optional label filter,
  and max results.
- `get_message_raw()` — fetches a message in `format=raw` (base64url RFC 2822),
  which is decoded and parsed by the existing `.eml` parser.
- `list_labels()` — lists all Gmail labels for the connected account.

### Automatic processing (`app/services/gmail_service/processor.py`)

`process_new_messages()`:
1. Loads stored credentials (refreshing the access token if expired).
2. Lists messages matching the placement keyword query.
3. For each message:
   - Skips if already stored (deduplication by Gmail message ID).
   - Decodes the raw message and parses it with the Phase 1 `.eml` parser.
   - Stores it as an `Email` record (source = "gmail").
   - Classifies it (Module B).
   - If it is a **selection announcement**, runs the extraction engine and
     creates a pending `ExtractionResult` for human review.

Shortlisted candidates are never treated as selected students. Nothing is
written to the official placement register until a human approves.

### Database model (`app/models/gmail_credentials.py`)

- `gmail_credentials` table: email_address (unique), access_token_encrypted,
  refresh_token_encrypted, token_expiry, scopes, is_active, timestamps.
- Tokens are encrypted with Fernet before storage; never plaintext.

## Frontend (Phase 2)

- **Settings page** — Gmail connection status, connect/disconnect buttons, OAuth
  callback handling (`?gmail=connected` or `?gmail=error`).
- **Inbox page** — "Connect Gmail account" button; when connected, keyword,
  label, from-date, and to-date filters plus a "Fetch from Gmail" button that
  calls `POST /api/gmail/process` and refreshes the email list.

## Phase 3 — Attachment processing

### Attachment service (`app/services/attachment_service/processor.py`)

- `extract_pdf_text()` — extracts text from PDF bytes using pdfplumber, with
  PyPDF2 fallback. Corrupt PDFs return empty text rather than crashing.
- `extract_docx_text()` — extracts text from DOCX bytes using python-docx,
  including paragraph and table content.
- `extract_attachment_text()` — dispatches to the correct extractor based on
  filename extension or MIME type. Supports `.pdf`, `.docx`, `.txt`; returns
  `None` for unsupported types (e.g. `.exe`, legacy `.doc`).
- `combine_email_and_attachments()` — joins email body and attachment texts
  with clear delimiters (`=== EMAIL BODY ===`, `=== ATTACHMENT: filename ===`),
  skipping attachments with no extractable text.

### Gmail attachment flow (`app/services/gmail_service/processor.py`)

`process_new_messages()` now:
1. Downloads all attachments from each Gmail message via the Gmail API
   (`users().messages().attachments().get()`).
2. Extracts text from each attachment using the attachment service.
3. Combines email body + attachment text before classification and extraction.
4. Records attachment filenames in the extraction result's `raw_extraction`
   under `attachment_files`.
5. Tracks attachment errors separately from message errors in `ProcessSummary`.

### Database

No new tables — attachment filenames are stored as metadata within
`extraction_results.raw_extraction`.

## Phase 4 — Dashboard & Analytics

### Enhanced stats endpoint (`app/api/routes/records.py`)

`GET /api/records/stats` now returns:
- Core metrics: total selected students, unique placed students, total companies,
  pending email reviews, highest package, average package
- Branch-wise statistics (grouped by Student.branch)
- Company-wise statistics (grouped by Company.name)
- Package distribution histogram (LPA ranges: 0-6, 6-10, 10-15, 15-20, 20+)

Query filters: `company`, `branch`, `status`, `date_from`, `date_to`.

Package values are parsed from CTC strings (e.g. "12 LPA" → 12.0) using regex.

### Frontend Dashboard (`frontend/src/pages/Dashboard.tsx`)

Built with Recharts:
- Six stat cards for key metrics
- Branch-wise BarChart
- Company-wise BarChart (top 10 companies)
- Package distribution PieChart with LPA range legend
- Filter bar: company, branch, status, date range, clear filters

### Database

No new tables.

## Phase 5 — Reliability & Production Hardening

### Audit Log API (`app/api/routes/audit.py`)

- `GET /api/audit` — List audit log entries with optional filtering by `table_name` and `action`
- `GET /api/audit/summary` — Count of audit actions grouped by table

Every approval and rejection writes an `AuditLog` record (table name, action, old/new values, changed by, timestamp).

### Backup & Recovery API (`app/api/routes/backup.py`)

- `POST /api/backup/database` — Download a timestamped copy of the SQLite database
- `POST /api/backup/excel` — Download a timestamped copy of the Excel placement register
- `POST /api/backup/restore` — Return documented restore instructions (restore is an operational procedure, not an API action, to prevent accidental data loss)

### Global Error Handling (`app/main.py`)

- `SQLAlchemyError` → 500 with "Database error" message
- Unexpected `Exception` → 500 with "An unexpected error occurred" message
- All errors are logged with request method and URL

### Frontend (Phase 5)

- **Audit Log page** — Summary cards by table/action, full log entries table
- **Backup page** — Database and Excel backup download buttons, restore instructions
- **Layout** — Audit Log and Backup added to sidebar navigation

### Tests (Phase 5 — 18 new tests)

| Test File | Tests |
|-----------|-------|
| `test_audit.py` | 5 — Empty logs, summary, approval audit, filters |
| `test_backup.py` | 6 — DB backup, Excel backup (missing/present), filename, restore docs |
| `test_error_handling.py` | 7 — 404s, nonexistent approval/reject, Gmail without credentials, health |

**Total: 184 tests** — 179 locally, plus 5 live PostgreSQL checks that skip
without a server and run in CI

Phase 21 test files:

| Test File | Covers |
|-----------|--------|
| `test_student_portal.py` | Registration/login, unverified 403, submit → approve → register, reject, duplicate 409, tracker CRUD, offer-letter upload + public verification |
| `test_drives.py` | Officer-only creation, 404s, CGPA/branch eligibility, duplicate application, `/my/applications` route-order regression, stage transitions |
| `test_analytics.py` | Dashboard aggregation, package bands, branch averages, repeat recruiters, trends, funnel, prediction, viewer 403 |
| `test_bulk_import.py` | Header aliases, in-file duplicate skipping, unreadable dates, missing name column, empty file, audit entry |
| `test_reports.py` | PDF output, `status` filter regression (shadowed `fastapi.status`), company/branch reports, auth |
| `test_startup.py` | Real lifespan boot, scheduler user selection, dev/prod `SECRET_KEY` behaviour |
| `test_postgres_dialect.py` | DDL compiles for PostgreSQL; analytics, funnel and drive ordering run against a real Postgres when `TEST_DATABASE_URL` is set |
| `test_migrations.py` | Migration round-trip (up/down/up), offline SQL, drift guard against the models, legacy-database stamping, missing-column diagnosis, Phase 23 audit backfill |
| `test_roster.py` | Template download, dry-run rollback, CSV/XLSX import, upsert + blank-cell preservation, validation errors, search/filters/pagination, role checks, detail + placement history, officer edits with audit |
| `test_offers.py` | Offer lifecycle statuses, policy defaults/permissions, submission/drive/approval enforcement, audited override, student accept/decline ownership, officer policy preview, verification-queue policy previews, student-facing policy preview, offer analytics, institution/public lifecycle and PDF |
| `test_institution_report.py` | Cohort metrics (all years and year-filtered), branch/recruiter tables, package bands, other outcomes, public aggregate whitelist, empty-database safety, PDF export, officer-only analytics |
| `test_audit_chain.py` | Genesis link, sequential chaining, multi-entry commit chaining, tamper/delete/raw-insert detection, auth requirement |
| `test_notifications_phase26.py` | Durable staff/student inbox scoping and read state, approval/rejection/offer-response notifications (actor exclusion), offer deadline bands and idempotency, drive eligibility/applied exclusion, reminders permissions, recipient constraint |
| `test_phase27_enhancements.py` | Register correction role/pending/duplicate guards, audit rows and hash-chain integrity, linked-student correction notice, offer-status filter, drive enum/blank validation and update/application/withdraw audits, student stage notices, withdrawal window/final-stage/re-apply rules, inbox category filter, unread toggle, clear-read scoping |

## Phase 21 — Portal ↔ register integration

### The core rule

There are two halves of the system and they use two different tables:

- `students` — the official register roster, written only by officers (via email
  approval and bulk import).
- `student_users` — portal accounts, created by students themselves.

A portal account is **not** a register record. It is linked to one by
registration number at read time (`find_register_student` in
`app/api/routes/student_portal.py`, normalising case/punctuation). No schema
migration is required, and a student who registers with a roll number that the
office has never seen simply has no linkage yet — which is reported honestly in
the UI instead of silently matching the wrong person.

### Submission → approval flow

```
POST /api/student/submissions
      │  requires user_type == "student"  and  student.is_verified
      ▼
placement_records row with approval_status="pending", email_id=None,
extraction_result_id=None            ← invisible to register, Excel, analytics
      │
      ▼
GET /api/verification/submissions (officer)
      │
      ├── POST /api/verification/submissions/{id}/approve
      │       approval_status="approved", approved_by/approved_at set,
      │       AuditLog(action="approve", source="student_portal")
      │
      └── POST /api/verification/submissions/{id}/reject
              approval_status="rejected", AuditLog(action="reject", reason)
```

Approval re-uses the same `PlacementRecord` table as email extraction, so every
existing consumer (register table, Excel export, stats, analytics, PDF reports)
picks student-submitted placements up with no extra work — and every one of them
filters on `approval_status == "approved"`.

Duplicates are rejected twice over: an explicit pre-check on
(student, company, normalised role), and the table's
`uq_placement_records_student_company_role` constraint as a backstop.

### Token separation (security fix)

Before Phase 21 both halves issued JWTs containing only `user_id`. Because
`users.id` and `student_users.id` are independent sequences, a student token
with `user_id = 1` authenticated as staff user 1 — full impersonation. Tokens now
carry `user_type`:

| Token | `user_type` | Accepted by |
|-------|-------------|-------------|
| Staff login | `"staff"` | `get_current_user` (all staff routes) |
| Student login | `"student"` | `get_current_student_user` (portal + drive student routes) |

`get_current_user` rejects `user_type == "student"` and
`get_current_student_user` requires it, so the two token worlds cannot cross.
On the client, students use a separate token key
(`placementsync_student_token`) and a separate axios instance (`studentApi`).

### Shared endpoints: `AnyUser`

Two endpoints are legitimately read by both halves: `GET /api/drives/open`
(a student must see what they can apply to) and `GET /api/drives/{id}`. Binding
them to the staff dependency made the student portal 401 on the one screen it
needs most. They now depend on `get_current_actor`, which accepts either token
and returns an explicit `Actor(user_type, user)` NamedTuple — the two ORM models
are never treated as interchangeable, they are just unwrapped on demand.

### Startup runs under a lifespan, and is tested

`app/main.py` registers an `asynccontextmanager` lifespan that validates
settings, creates tables, starts the polling scheduler, and stops it on shutdown.
Two bugs hid here for a while:

- `TestClient(app)` used **without** a context manager does not run startup or
  shutdown handlers, so a `NameError` in the startup path (`validate_settings`
  was never imported) passed the whole suite while `uvicorn app.main:app` crashed
  immediately. `tests/test_startup.py` now enters `with TestClient(app)` so the
  lifespan is exercised for real.
- The scheduler used to create a job for **every** active user, including those
  with no Gmail credential, producing a failing job every interval. It now
  requires `polling_enabled` and an active `GmailCredential`, and honours each
  user's `poll_interval_minutes`.

### Offer letters

Students upload PDF/PNG/JPEG (≤10 MB, sniffed by content type, stored under a
UUID filename) and receive a `verification_code`. The public endpoint
`GET /api/student/verify/{code}` lets a recruiter or parent confirm the document
without an account. Officers verify or reject from the same queue; the code is
stable across the decision and the response states plainly whether the office
has actually verified it.

### Placement drives

`placement_drives` hold eligibility rules as free text (`min_cgpa`,
comma-separated `eligible_branches` / `eligible_academic_years`), so an officer
can type "CSE, ISE, ECE" without a taxonomy. `_check_eligibility` compares
parsed CGPA and normalised branch/year strings and returns a human-readable
reason, which is surfaced verbatim to the student. Application stages are a
fixed list (`applied → shortlisted → interviewed → selected | rejected`) so the
analytics funnel stays meaningful.

> Route-ordering note: `/api/drives/my/applications` and `/api/drives/open` are
> declared **before** `/api/drives/{drive_id}`, otherwise FastAPI would match
> them as a drive ID and 422.

### Analytics

`app/services/analytics_service.py` aggregates in Python over approved records
rather than in SQL. `date_trunc` (PostgreSQL) and `strftime` (SQLite) are not
interchangeable, and `func.cast(..., type_=float)` silently misbehaves on
string columns, so bucketing by month/year in Python is the portable choice and
the register is small enough that it costs nothing. Package values are parsed
with `parse_package`, which ignores "Not disclosed" instead of counting it as
zero.

### Bulk import hardening

`app/services/bulk_import_service.py`:

- header aliases (`Reg. No`, `reg_no`, `roll_number`, `USN` → `registration_number`);
- in-file duplicate detection via a `seen` set, plus a DB lookup — sessions run
  with `autoflush=False`, so a row added earlier in the same file is *not*
  visible to a query, and `db.rollback()` inside the loop would discard the
  whole import;
- unparseable dates are reported as warnings and the row is imported without one
  rather than dropped;
- a row without a student name is reported by row number;
- imported rows are `approved` (an officer uploading a file is the approval) and
  the route writes `AuditLog(action="bulk_import")`.

### Frontend additions

| Page | Route | Notes |
|------|-------|-------|
| Verification | `/verification` | Three tabs: submissions, offer letters, student accounts |
| Drives | `/drives` | Create drive, expand applications, change stage inline |
| Analytics | `/analytics` | Trend line, package pie, branch bars, year bars, repeat recruiters, funnel |
| Student portal | `/student` | Five tabs; own layout and nav, not the staff `Layout` |
| Student sign-in | `/student/login` | Register or sign in; staff login links here |

Every staff route is wrapped in `ProtectedRoute`; `/student` is wrapped in
`StudentRoute`. The production bundle is split into `react`, `charts` and app
chunks (`vite.config.ts` → `manualChunks`).

The notification socket URL is derived at runtime
(`useNotifications.resolveSocketUrl`) instead of being hardcoded to
`ws://localhost:8000`: `wss:` when the page is HTTPS, the backend host under
`vite dev` on port 5173, same-origin otherwise, and `VITE_WS_URL` overrides all.
Reconnection is retried every 5 s until the component unmounts.

## Schema evolution (Phase 22)

`create_all` was the original schema mechanism, and it has a fatal property: it
creates missing *tables* but never alters existing ones. Adding a column to a
model therefore worked on a fresh database and silently did nothing on a
deployed one, until a request touched the column and returned a 500.

The schema is now owned by Alembic:

```
backend/alembic.ini            # script location; the URL comes from settings
backend/alembic/env.py         # imports app.models so autogenerate sees everything
backend/alembic/versions/      # 0001 initial schema (all 23 tables)
app/core/migrations.py         # startup entry point + drift detection
```

Decisions worth knowing:

- **`env.py` resolves the URL from `app.core.config`**, so `alembic upgrade head`
  and the running app always agree on the database. A caller that sets
  `sqlalchemy.url` explicitly (the tests) wins, which is how a throwaway database
  is migrated without touching the application's engine.
- **`render_as_batch` is enabled for SQLite.** SQLite cannot `ALTER COLUMN`, so
  without batch mode a column change generated by autogenerate fails on the
  development database. Postgres keeps plain `ALTER`.
- **Startup migrates** (`prepare_database()` in the lifespan), then runs
  `verify_schema()`. `AUTO_MIGRATE=false` turns the upgrade off for deployments
  that migrate out-of-band with several workers.
- **A pre-Alembic database is adopted, not rebuilt.** If it has the tables but no
  `alembic_version`, the schema is compared to the models first; matching
  databases are stamped `head` (rows untouched), mismatched ones make startup
  fail with the missing columns listed.
- **The suite keeps `create_all`.** Tests build and drop a throwaway schema per
  run; migrating would be slower and would leave an `alembic_version` table in a
  file that is deleted anyway. `APP_ENV=testing` selects this path.

The guard that keeps this honest is `test_migrated_schema_matches_the_models`:
it applies every revision to an empty database and runs Alembic's
`compare_metadata` against `Base.metadata`. A model change without a revision
fails the suite rather than the deployment.

## Phase 23 — Roster, institution report, audit hash chain

### Student roster (`app/services/roster_service.py`, `app/api/routes/students.py`)

The `students` table gained `email`, `phone`, `cgpa`, `backlogs`,
`academic_year` and `is_active` (server default true, written as `sa.true()` so
the same DDL works on SQLite and PostgreSQL — autogenerate had emitted a
SQLite-only `text("1")` default).

Roster import rules:

- **Upsert key is `registration_number`.** A row whose registration number
  already exists updates that student (so a student created by email approval or
  bulk import is enriched rather than duplicated).
- **Blank cells never erase data.** Only non-empty parsed values are written, and
  an unparseable value (bad email, CGPA outside 0–10, negative backlogs) is
  ignored with a row error while the rest of the row still imports.
- **`dry_run=true` previews and rolls back.** The route reads the same file
  through the same code path, returns counts plus an up-to-50-row preview
  (`action`, `changed_fields`), and calls `db.rollback()` without writing an
  audit entry. A commit writes one `AuditLog(action="roster_import")` summary.
- Column headers are matched through `ROSTER_COLUMN_ALIASES` after
  lowercasing and replacing punctuation with underscores, so `Reg. No`,
  `Roll Number`, `USN`, `Dept`, `Batch` and `Mobile` all work.
- Reading uses `openpyxl` for `.xlsx`/`.xlsm` and stdlib `csv` for CSV; a
  legacy `.xls` is rejected with a clear message; uploads are capped at 5 MB.

`GET /api/students` supports search (name/reg/email/phone/branch), branch,
academic year, active flag and offset pagination, and returns
`placement_count` (approved offers) per row. `GET /api/students/{id}` returns
master data, full placement history and whether a portal account matches the
student's registration number or email. `PUT /api/students/{id}` is
officer-only, clears nullable fields when sent an empty string, validates
email/CGPA/backlogs, and writes an `AuditLog(action="update")` with old/new
values.

### Institution report (`analytics_service.get_institution_report`)

Definitions, stated so a NAAC/NIRF submission is defensible:

- **Cohort** = rows in `students`, optionally filtered by `academic_year`.
  Students added by email/bulk import without an academic year are included in
  "All years" and excluded from a year-filtered report.
- **Offers** = approved `placement_records` belonging to cohort students. Pending
  and rejected submissions never count.
- **Placement rate** = distinct placed cohort students ÷ *all* cohort students
  (inactive/alumni included), ×100. `active_students` is reported separately so
  the denominator cannot be mistaken for the active count.
- **Package statistics** (highest, average, median) use numeric packages only;
  "Not disclosed" is excluded via `parse_package`.
- **Branches** come from the roster too, so a branch with zero placements still
  appears with a 0% row, and "Unknown" collects students with no branch.
- **Other outcomes** (higher studies admitted, government jobs selected, active
  startups) are counted from the tracking tables, filtered by the student's
  `academic_year` when a year is selected.

`GET /api/analytics/institution` is officer-only. `GET /api/reports/institution`
produces the PDF from the same service (viewers may download it).
`GET /api/public/placement-stats` is the only unauthenticated data endpoint: it
rebuilds the report and returns an explicitly whitelisted subset of aggregate
fields (`get_public_placement_stats`), so a future field added to the internal
report does not automatically become public. Tests assert no student name,
registration number, email or phone appears in the serialized response.

### Tamper-evident audit chain (`app/models/audit_log.py`, `app/services/audit_chain.py`)

Each `audit_logs` row has `prev_hash` and `entry_hash` (64-char hex):

```
genesis_hash = "0" * 64
entry_hash   = sha256(prev_hash + "|" + canonical_json({
    table_name, record_id, action, old_values, new_values, changed_by,
}))
```

`old_values`/`new_values` are normalized to `"{}"` when null and serialized
with `sort_keys=True, separators=(",", ":"), ensure_ascii=True`, so the hash
does not depend on Python's default separators or dict order.

Why a `Session` `before_flush` listener rather than per-route hashing: many
routes add an `AuditLog` and commit directly, and some add several entries in
one transaction. The listener queries the current tail hash (`with_for_update()`
on dialects that support it), chains every new `AuditLog` in `session.new` in
order, and stamps both fields before the INSERT. Bulk `Query.update()` calls and
raw SQL bypass ORM events — which is the point: they are exactly the tampering
the chain is meant to catch.

`verify_audit_chain()` walks rows by `id`, checks:
1. both hash fields are present (else "written outside the application or
   predates the backfill"),
2. `prev_hash` equals the previous `entry_hash` (else a row was deleted,
   reordered or inserted mid-log),
3. recomputing `entry_hash` from the current row content matches (else the row
   was modified after it was written).

It returns the first failing entry id, the reason, counts checked, and the
current head hash. Known limits: truncating the newest rows cannot be detected
without an external anchor (the UI offers a copy button for the head hash so it
can be recorded elsewhere), and an attacker who can rewrite the entire table can
recompute the whole chain. The migration `9d2b66ed5521` backfills hashes for
pre-existing rows using an inlined copy of the hash logic; imports in migrations
would break when the model module changes.

### Frontend additions (Phase 23)

| Page | Route | Notes |
|------|-------|-------|
| Students | `/students` | Filters, paginated roster table, import panel with dry-run preview, detail drawer with edit form and placement history |
| Institution Report | `/institution` | Year filter, KPI cards, package band and branch-rate charts, branch/recruiter tables, outcomes, PDF download, link to `/stats` |
| Public stats | `/stats` | Unauthenticated standalone layout; uses its own axios client with no auth interceptor or 401 redirect, so a stale staff token cannot bounce a visitor to login |
| Audit Log | `/audit` | Chain integrity panel (auto-runs on open, re-run button, head hash copy) and entry hash column |

## Phase 24 — Offer lifecycle, one-offer policy, offer analytics

### Data model

- **`placement_records` offer fields** — `offer_status` (string, server default
  `offered`), `offer_deadline`, `joining_date`, `offer_status_note`,
  `offer_status_updated_at`, `offer_status_updated_by`. `approval_status` keeps
  its meaning (is the record in the official register); `offer_status` is the
  post-approval lifecycle: `offered | accepted | declined | joined | revoked`.
  Every existing approved record becomes `offered` through the migration server
  default, so no backfill script is needed and no existing workflow changes.
- **`placement_policies`** — a singleton row (`id = 1`) with
  `one_offer_policy` (default **false**), `dream_offer_threshold`,
  `dream_offer_delta`, `policy_note` and `updated_by`. Storing the rule in the
  database versions it with the rest of the schema and lets an officer turn it
  on from the UI; the row is created lazily by `get_or_create_policy()` so an
  untouched installation has no policy row at all.
- Migration `b7c1e4a92f30` creates both and is covered by
  `test_phase24_migration_defaults_existing_records_to_offered`.

### Policy evaluation (`app/services/offer_policy.py`)

- Only **approved** records with an active status (`offered`, `accepted`,
  `joined`) count. Pending submissions are proposals, not offers; `declined`
  and `revoked` offers do not block a replacement.
- Decision order when `one_offer_policy` is on and the student has active
  offers: a new package at or above `dream_offer_threshold` is allowed; otherwise
  a package at least `dream_offer_delta` above the student's best active package
  is allowed; otherwise blocked. A package that cannot be parsed via
  `parse_package` is blocked when an active offer exists because neither
  exception can be evaluated.
- `evaluate_offer()` returns the decision plus the active offers, best current
  package and policy snapshot so the UI (and `/api/policy/check`) can explain
  exactly why an offer was blocked.
- Enforcement points:
  1. `POST /api/student/submissions` — a blocked submission is rejected with 400
     before a pending record is created.
  2. `POST /api/drives/{id}/apply` — checked only when the drive has a parseable
     `package_max`/`package_min` and the portal account maps to a register
     student (`student_link.find_register_student`, registration number
     normalised for case/punctuation; moved out of `student_portal` so drive and
     offer logic share one rule).
  3. `POST /api/verification/submissions/{id}/approve` — re-checked because the
     policy may have been switched on or other offers approved after the
     student submitted. A block returns 409 asking for `override=true` and a
     reason; override without a reason is 400, and the approve audit row records
     `policy_override`, `policy_override_reason` and `policy_reason`.
- `GET /api/policy` is available to any signed-in user; `PUT /api/policy` is
  officer-only and writes an audit entry (`placement_policies`, action
  `update`). A negative threshold/delta is rejected by Pydantic.

### Offer status changes

`apply_offer_status()` centralises the field updates plus the audit entry:

- Officer `PATCH /api/records/{id}/offer-status` sets any of the five statuses on
  an approved record and can update or clear `offer_deadline`/`joining_date`.
  Partial payloads leave omitted fields untouched (`model_fields_set`),
  including the note.
- Student `POST /api/student/offers/{id}/respond` accepts only `accepted` or
  `declined`, only on the student's own approved record (resolved by
  registration number), otherwise 404; it writes `student_offer_response`.
- `apply_offer_status` stamps `offer_status_updated_at/by` (actor username for
  officers, email for students) and stores old/new values.

### Offer analytics (`analytics_service.get_offer_analytics`)

`GET /api/analytics/offers` (officer-only, optional `academic_year`) returns:

- `total_offers`, `offers_by_status` and `students_with_offers`/`accepted`/
  `joined` plus `acceptance_rate` and `joining_rate`. Rates are **student-based**
  (a student with an accepted and a declined offer counts once in the numerator
  and once in the denominator), and accepted includes joined.
- `by_branch` and `by_company` with per-status counts, accepted/joined students
  and acceptance rate.
- `upcoming_deadlines` — active offers with a future deadline, soonest first,
  capped at 20, with `days_left`.

The same `_offer_lifecycle()` aggregate is added to the institution report
(`offer_lifecycle`) and whitelisted for public stats. The institution PDF gains
an **Offer Outcomes** section. Pending submissions never appear in any of these
numbers.

### Frontend additions (Phase 24)

| Page | Route | Notes |
|------|-------|-------|
| Offers & Policy | `/offers` | Policy form (enforce toggle, threshold, delta, note) with audit hint, KPI cards, status breakdown, upcoming deadlines, branch/company tables, searchable offer register with inline status select and per-offer details/date/note editor |
| Placement Register | `/register` | Offer status badge column |
| Students | `/students` | Offer status badge and deadline in placement history |
| Student portal | `/student` | Confirmed offers show status, deadline, joining date and note, with Accept / Decline buttons (finalised `joined`/`revoked` offers are read-only) |
| Institution Report | `/institution` | Offer outcomes panel (status counts, students with offers, acceptance/joining rates) |
| Public stats | `/stats` | Aggregate offer outcomes panel, counts and rates only |

`OfferStatusBadge` centralises labels, colours and status ordering. The student
portal refreshes all data after a response so the dashboard counts update
without a reload.

## Phase 25 — Policy-aware verification, live student preview, command center and responsive console

Phase 25 has **no schema change and no migration**. It adds two read
endpoints and reworks the officer and student decision flows so the policy is
visible before a button is pressed.

### Verification queue policy preview

`GET /api/verification/submissions` calls `_policy_preview()` for every
returned row. For a `pending` record it runs the same `evaluate_offer()` used
by approval, with `exclude_record_id=record.id`, and attaches:

```json
{
  "one_offer_policy": true,
  "allowed": false,
  "reason": "The student already holds 8 LPA. ...",
  "best_current_package": 8.0,
  "active_offer_count": 1
}
```

Approved/rejected rows carry `"policy": null`. The preview is **advisory**: the
approval endpoint still re-evaluates the policy inside the same request that
writes the register, and a block still returns 409. The frontend uses the
preview to label a row **Policy block** with its reason and to offer
**Override & approve**; if the preview was stale and the server returns 409,
the same override dialog opens with the server's message.

### Student-facing policy preview

`GET /api/student/offer-policy?package=...` returns the `evaluate_offer()`
decision for the signed-in student plus `register_linked`. A student whose
roll number does not match a register row receives `register_linked: false`,
`allowed: true` and an explanation — never a 404 or another student's offers.
The endpoint commits the lazily created singleton policy row just like
`GET /api/policy`.

The student submit form debounces the package field (400 ms) and calls this
endpoint. It shows the allowed/blocked reason and any placement-office note,
and disables submit while the entered package is blocked. The server-side
checks on `POST /api/student/submissions` and approval remain the authority.

### Decision dialogs

`components/Modal.tsx` is a shared dialog with Escape/backdrop close, body
scroll lock and `role="dialog" aria-modal="true"`. The Verification page uses
it for:

- **Override & approve** — explains the policy reason, requires a non-empty
  reason, then calls `approve?override=true&reason=...`. The audit entry is
  written by the existing approval path.
- **Reject submission** — replaces the hardcoded `"Rejected by placement office"`
  text with an editable reason (defaulted, non-empty) saved in the audit log.

### Dashboard command center

`Dashboard.tsx` fetches `recordsService.stats`, `analyticsService.offers` and
`verificationService.summary` with `Promise.allSettled`, so a role that cannot
call an officer-only endpoint still sees its placement stats. It adds:

- Four quick-action links (Verification queue, Review queue, Offers & policy,
  Institution report) with live counters where available.
- An **Offer deadlines** panel showing up to five rows from
  `upcoming_deadlines` with days-left badges (red ≤ 3, amber ≤ 7), linking to
  `/offers`.
- A skeleton loading state instead of a plain "Loading statistics…" line.

### Responsive navigation and notifications

`Layout.tsx` groups the sidebar into **Workflow / Records / Insights / System**
and keeps active-route matching exact for `/` and prefix-aware otherwise.
Below `md` the sidebar is replaced by a slide-over drawer with a backdrop,
Escape close, body scroll lock and close-on-navigate; the header carries a
hamburger button and a current-page label on wide screens. The user chip reads
`authService.me()` once (the login response only contains a token) and falls
back to cached `placementsync_user` fields.

Notifications are now a toggleable dropdown instead of an always-rendered box:
click-outside and Escape close it, the bell shows the unread badge, the panel
shows live/reconnecting status, an empty state, the latest messages, and a
**Mark all read** action. Opening the panel no longer clears unread messages by
accident. (Phase 26 replaces the in-memory message list with the durable inbox
described below; the panel shell and WebSocket status dot are unchanged.)

## Phase 26 — Persistent notifications and deadline reminders

### Why

Before Phase 26 the bell was fed only by in-memory WebSocket frames. A reload,
a disconnected socket or a server restart lost every unread event, and nothing
ever reminded a student or officer that an offer response or drive registration
deadline was approaching.

### Data model

`notifications` (migration `d4f2a8c1b6e9`) has one recipient per row, either
`recipient_user_id` (staff) or `recipient_student_id` (portal student), enforced
by `ck_notifications_single_recipient`. `audience` mirrors that choice,
`category` (`verification`, `offer`, `drive`) groups the inbox, and
`severity` (`info`, `success`, `warning`) drives UI accents. `dedupe_key` is
unique; scheduled reminders put the recipient id in the key, so the same band
for the same person can never be inserted twice even if two scans race (the
loser rolls back a savepoint and reuses the existing row).

### Writing notifications

`app/services/notification_service/store.py` exposes `create_notification`,
`notify_staff`, `notify_student`, `mark_read` and `serialize_notification`.
Routes call these inside the same database transaction as the business change:

| Trigger | Staff copy | Student copy |
|---|---|---|
| Student submits a placement | all active officers (new submission) | — |
| Officer approves/rejects a submission | all other active officers | linked portal student |
| Student accepts/declines an offer | all active officers | — |
| Offer letter uploaded | all active officers | — |
| Offer letter verified/rejected | — | owner student |
| Student account verified | — | that student |
| Student applies to a drive | all active officers | — |

Staff fan-out skips the acting officer (`exclude_user_id`) so an officer does
not get a notification for their own click. The existing WebSocket event is
still broadcast after commit; the staff hook treats any frame as a signal to
refetch the durable inbox. The hook also polls every 60 seconds, and students
poll on the same cadence because their portal has no WebSocket.

### Inbox API and scoping

`GET /api/notifications` (`unread_only`, `limit`, `offset`),
`GET /api/notifications/unread-count`, `POST /api/notifications/{id}/read` and
`POST /api/notifications/read-all` are declared with `AnyUser`, so either token
type is accepted. `_scoped_query` filters by `recipient_student_id` for student
tokens and `recipient_user_id` for staff tokens; a row belonging to someone
else is invisible and returns 404 on read. `POST /api/notifications/reminders/run`
is officer-only and accepts an optional `as_of` timestamp.

### Reminder scanner

`app/services/reminder_service.py` evaluates deadlines in UTC dates and maps
days remaining to bands: `7d` (<= 7), `3d` (<= 3), `1d` (<= 1), `today` (0) and
`overdue` (< 0). Each band is a separate dedupe scope, so a deadline produces
at most five reminders over its lifetime and a missed run is caught up by the
next scan without flooding every earlier band.

- **Offer deadlines** — approved records in `offered` status with a deadline.
  Staff are notified with a link to `/offers`; the linked portal student
  (matched by normalised roll number) is asked to accept or decline. Once the
  offer is accepted/declined/revoked, it leaves the scan.
- **Drive registration** — scheduled/ongoing drives with `registration_end`.
  Staff are notified; verified active students who pass the shared branch,
  academic-year and CGPA check and have not already applied are notified for
  non-overdue bands. An overdue drive notifies staff only.

The scanner is scheduled by `SchedulerService.schedule_reminders` with a daily
`CronTrigger` at `REMINDER_HOUR:REMINDER_MINUTE` (server local time, default
08:00) and an immediate first run on startup. `REMINDERS_ENABLED=false` skips
scheduling. The manual endpoint runs the same function.

### Frontend

`useNotifications` now owns a server-backed list: initial fetch, 60-second
poll, refetch on WebSocket open and on every non-pong frame, optimistic-safe
per-item read and mark-all-read. The dropdown renders the durable rows (title,
message, relative severity dot, unread highlight) and navigates to the row's
`link` after marking it read. The student portal adds a **Notifications** tab,
a header bell with an unread badge and the same per-item/mark-all actions.

## Phase 27 — Register corrections, drive lifecycle and inbox controls

Phase 27 is an enhancement pass over existing features and adds **no migration**
(code-only from `d4f2a8c1b6e9`). It keeps the rule-based, audited, human-gated
model intact while closing day-to-day workflow gaps.

### Register corrections

`PATCH /api/records/{record_id}` (`PlacementOfficerUser`) accepts
`PlacementRecordCorrection`: only `job_role`, `package`, `selection_date` and
`status` exist on the schema. `approval_status`, student/company links and offer
lifecycle fields cannot be supplied, so a correction can never re-open or bypass
the verification gate. Pending or rejected records return 400 and non-officer
staff get 403 (students are rejected as staff credentials with 401).

Fields use `exclude_unset` semantics: omitted fields are untouched, explicit
`null` (or blank optional text) clears a field, a blank `status` or empty/no-op
payload is a 400, and equality is evaluated in UTC for dates. A changed
`job_role` is checked against the `(student_id, company_id, job_role)` unique
key and returns 409 before anything is written. An accepted correction writes an
`AuditLog` row (`table_name="placement_records"`, `action="correct"`, JSON old and
new values, acting officer) and notifies the linked portal student through
`find_portal_student` (`record_corrected`, category `verification`). The Register
page exposes an Edit dialog only to officers/admins (resolved via
`authService.me()`), sends only changed fields, and keeps the row in sync
without a full reload.

Register filtering now includes `offer_status` on `GET /api/records` and
`GET /api/excel/export`. The Register page debounces text filters (300 ms),
offers an All offer-statuses dropdown, shows the filtered count and a Clear
filters action, and carries the active filters into the Excel export.

### Drive lifecycle and student withdrawal

`PlacementDriveBase` and `PlacementDriveUpdate` validate `status` against
`scheduled/ongoing/completed/cancelled`, `job_type` against
`full_time/internship/both`, and reject a blank `company_name`. Drive create,
update and delete write `AuditLog` rows; updating `status` or any other field is
an ordinary audited officer edit, and explicit `null` for required fields is a
400. Application create, stage change and withdrawal are audited too; stage
changes notify the student (`drive_application_updated`, category `drive`) and
re-submitting the same stage is a no-op.

`DELETE /api/drives/{drive_id}/applications/me` (`StudentUserDep`) lets a
student withdraw only when they have an application, the drive is not
`completed`/`cancelled`, the application has not reached a final decision
(`selected`/`rejected`), and `registration_end` (when set) is still in the
future. Withdrawal deletes the application row (so re-applying stays possible
while registration is open), writes `action="withdraw"` to the audit log and
notifies all staff (`drive_application_withdrawn`). The Drives page adds an
inline status selector with busy state and a full edit dialog (eligibility,
dates, package, location, job type and round checkboxes); the student portal
shows the applied stage with a Withdraw action for non-final decisions and
disables Apply after registration closes.

### Inbox controls

`GET /api/notifications` now accepts `category` (trimmed/lowercased) alongside
`unread_only`. `POST /api/notifications/{id}/unread` flips one row back to
unread and clears `read_at`; `DELETE /api/notifications/read` deletes all read
rows owned by the caller and returns `{deleted, unread}`. All of these use the
existing `_scoped_query`, so cross-user ids remain 404 and clears are per
caller. The staff bell adds All/Unread/Verification/Offers/Drives filter chips,
a per-item read/unread toggle, Clear read and Show all; the student portal
Notifications tab gets the same filters, mark-unread, clear-read and a
server-backed Load more (page size grows by 50). The staff hook stores the
active server filter and refetches when chips change; the student portal keeps
filter/limit state and resets to 50 on filter change.

## Limitations (after Phase 27)

- Student matching is by name (+ registration number when present); two
  different students with identical names are treated as one. Portal
  registration numbers must be unique, which limits this on the portal side.
- Gmail credentials are stored for a single account (no per-officer mailboxes).
- Legacy `.doc` files (binary Word format) are not supported — only `.docx`.
- Analytics are computed from approved records only, in Python, per request. Fine
  for a college register; a university-scale dataset would need SQL aggregation
  or a materialised summary.
- Database backup is SQLite-only (PostgreSQL would require `pg_dump`).
- The placement-readiness score in `/api/analytics/predict/{id}` is a transparent
  rule-based heuristic, not a trained model. It returns every factor so an
  officer can audit it, and it must not be used to auto-reject candidates.
- Offer-letter uploads are validated by content type and size, not by scanning
  for malware or verifying the document against the recruiter.
- Migrations run once at startup in a single process. Several workers starting
  simultaneously must set `AUTO_MIGRATE=false` and migrate before they start;
  there is no advisory lock.
- `verify_schema()` checks for missing tables and columns only. Index, constraint
  and type drift are reported by `alembic check` in CI, not at runtime.
- Roster `dry_run` rolls back the request's session; it is a preview, not a
  concurrency lock. A commit computes what it writes at commit time, so a
  concurrent edit between preview and commit is overwritten by the file's
  non-blank values. The import also does not reject a student who appears twice
  under different spellings of the same registration number (case differences
  are treated as distinct keys).
- The institution report counts students by the `students.academic_year` field
  only; a roster without that column populated reports everyone under
  "All years". Branch-wise rates compare cohorts with very different sizes,
  so the report shows raw counts alongside every percentage.
- Audit chain truncation of the newest entries is undetectable without an
  external copy of the head hash, and an attacker with full write access to the
  database can recompute the entire chain. The chain detects partial tampering
  by someone who can run SQL but does not re-hash the log; it is not a
  substitute for off-site backups or database access controls.
- The public stats endpoint is unauthenticated by design; it exposes aggregate
  counts, rates, branch names and recruiter (company) names only. Whether a
  college wants recruiter names public is a policy decision for the operator.
- Roster import is synchronous and capped at 5 MB; very large files are not
  queued in the background.
- The one-offer policy applies to *new* offers only; turning it on does not
  revoke offers a student already holds. Enabling it can block a pending
  submission whose package would not qualify, and approval re-checks it, but
  existing active offers remain until an officer changes their offer status.
- Package comparisons use the numeric value from `parse_package`; non-numeric
  packages ("Not disclosed", "Negotiable") cannot qualify for the dream-offer
  exception and are blocked when enforcement is on and an active offer exists.
- Offer analytics are student-based for rates (one count per student) while
  status counts are per offer, so a student with several offers may be counted
  in more than one status bucket. Deadline timestamps are stored in UTC and
  displayed in local time; "days left" is whole days computed server-side.
- The student portal can accept or decline any approved offer even after a
  previous response, but cannot set `joined` or `revoked`; those remain
  officer-only so the register reflects verified joining.
- The verification queue policy preview is computed per pending row (up to
  200 rows) with two small queries per row. That is fine for a college-sized
  queue; a larger deployment should batch active offers by student id.
- The queue preview can go stale if the policy or the student's offers change
  between loading the list and clicking Approve. Approval always re-checks and
  the resulting 409 opens the override dialog, so no policy block can be
  bypassed by the stale preview.
- The student preview evaluates a candidate package without reserving a slot;
  two submissions made at the same moment are still subject to the duplicate
  check and the approval-time policy re-check. Entering no package while the
  student holds an active offer returns a blocked preview, but the form only
  disables submit once a package is typed so the hint can explain the rule.
- Dashboard quick actions and the offer-deadlines panel call officer-only
  endpoints (`verification/summary`, `analytics/offers`). A non-officer role
  sees the cards without counters and no deadlines panel rather than an error.
- Notifications are in-app only (no email/SMS/push delivery) and have no
  automatic retention policy: read rows accumulate until the recipient uses
  **Clear read** (permanent, no undo) or an operator prunes them. There are no
  per-user mute or category preferences; every active officer receives a staff
  copy of each event.
- Register corrections are limited to role, package, selection date and status;
  changing student/company links or approval status is deliberately not possible
  through that endpoint and would need a separate audited workflow.
- Withdrawing a drive application deletes the application row so the student can
  re-apply; the previous pipeline stage remains only in the audit log and a
  re-applied student starts again at `applied`.
- Drive status/detail edits notify nobody; students see the change on their next
  portal load or poll. Only application stage changes create a student
  notification.
- The reminder scanner compares UTC calendar dates, so a deadline at 23:00
  local time may already report "today" or "overdue" relative to the server
  date; "days left" is a whole-day bucket, not an hour count. Bands are at most
  five notifications per deadline and a person cannot opt out.
- The daily reminder job runs inside the FastAPI process (one APScheduler
  thread per worker). Multiple workers each run the scan; the unique
  `dedupe_key` prevents duplicate rows, but the job is not a distributed
  scheduler and runs on server local time.
- The student portal has no WebSocket; it picks up new notifications on load,
  after actions, and on its 60-second poll, so a reminder can lag by up to a
  minute. Mobile navigation is responsive CSS, not an installable/offline PWA.



