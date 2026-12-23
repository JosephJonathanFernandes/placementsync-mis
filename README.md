# PlacementSync — Intelligent Placement Information Management System

> Automate placement record entry from coordinator emails with human verification,
> Excel register, and analytics dashboard.

![PlacementSync](https://img.shields.io/badge/status-production--ready-green)
![Python](https://img.shields.io/badge/python-3.12+-blue)
![FastAPI](https://img.shields.io/badge/fastapi-0.115-green)
![React](https://img.shields.io/badge/react-18-blue)
![Tests](https://img.shields.io/badge/tests-184%20passing-brightgreen)

## What PlacementSync does

A college placement coordinator sends emails announcing student selections at different companies. Instead of manually reading emails and updating Excel, PlacementSync:

1. **Reads** placement-related emails (`.eml` upload or Gmail API OAuth 2.0)
2. **Classifies** each email (selection, shortlisting, interview, offer letter, general, unrelated)
3. **Extracts** structured info — company, student names, reg numbers, branches, roles, CTC/packages, dates
4. **Downloads & parses attachments** (PDF/DOCX) and includes them in extraction
5. **Displays** extracted info for **human verification** — nothing is recorded without approval
6. **Saves** approved records to a SQLite database (PostgreSQL-swappable)
7. **Updates** an Excel placement register (append-only, duplicate-safe)
8. **Shows** a dashboard with charts (branch-wise, company-wise, package distribution)
9. **Tracks** every change in an audit log
10. **Backs up** the database and Excel register on demand

Around that core sits the placement-office workflow:

11. **Student portal** — students sign in with their own account, track applications, apply to drives and submit a placement for verification. Nothing a student submits reaches the register directly.
12. **Officer verification queue** — one screen for pending student submissions, uploaded offer letters and unverified student accounts.
13. **Placement drives** — create a drive with CGPA/branch/year eligibility, let students apply, and move candidates through applied → shortlisted → interviewed → selected.
14. **Advanced analytics** — trends, package bands, branch averages, repeat recruiters, year-over-year comparison and an application funnel.
15. **Bulk import** — officer-uploaded CSV/Excel becomes approved register rows, with alias-tolerant headers, duplicate skipping and an audit entry.
16. **Student roster** — import a CSV/Excel roster (with a dry-run preview before anything is saved), keep master data (registration number, branch, contact details, CGPA, backlogs, batch, active status), search the roster, and inspect each student's master data and placement history. Re-importing updates by registration number and blank cells never erase existing values.
17. **Institution report pack** — a NAAC/NIRF-style cohort report (students on the roster, optionally filtered by academic year) with placement rate, offers per student, highest/average/median package, package bands, branch-wise and recruiter tables, and other outcomes (higher studies, government jobs, startups). Downloadable as a PDF, plus an unauthenticated aggregate-only public stats page at `/stats`.
18. **Tamper-evident audit chain** — every audit entry is chained to the previous one with SHA-256 (`prev_hash` / `entry_hash`). The Audit Log page verifies the chain and names the first entry that was modified, deleted, inserted or reordered.
19. **Offer lifecycle & one-offer policy** — every approved record moves through `offered → accepted / declined / joined / revoked`. Students accept or decline their own offers in the portal; officers can update any offer in **Offers & Policy**. An opt-in one-offer policy blocks a second active offer unless it clears a dream-offer threshold or delta (checked on student submission, drive application and re-checked at approval, where an officer can override with an audited reason). Offer analytics cover status counts, student-based acceptance/joining rates, branch and company breakdowns and upcoming deadlines, and flow into the institution report, PDF pack and public stats.
20. **Policy-aware workflow & responsive console** — the verification queue flags policy-blocked submissions before an officer clicks Approve, opens an override dialog with a required audit reason (and a reject dialog with a reason instead of a hardcoded string), and students get a live one-offer policy check while filling the submission form. The dashboard adds quick actions and upcoming offer deadlines; the app shell groups navigation, works on phones with a slide-over menu, and has a toggleable notifications panel with empty state.
21. **Persistent notifications & deadline reminders** — notifications for both staff and students are stored in the database, so verification outcomes, offer responses, drive applications and offer-letter decisions survive reloads and disconnects. A daily scanner (with an officer-triggered run endpoint) creates deduplicated reminders for offer response deadlines and drive registration closings in 7-day, 3-day, 1-day, due-today and overdue bands; drive reminders go only to eligible verified students who have not applied. The staff bell and the student portal read the same inbox API with per-user scoping and read/unread state.
22. **Register corrections, drive lifecycle & inbox controls** — officers can correct verified register details (role, package, selection date, status) in place without touching the approval gate; every correction writes an audit row and notifies the linked student. Register filters debounce as you type, add an offer-status filter and carry into the Excel export. Drives validate lifecycle status and job type, expose inline status and edit controls, and let students withdraw and re-apply while registration is open (audited and staff-notified). Both inboxes add category/unread filters, mark-unread, clear-read and load-more.

## Core principles

- **Human approval is mandatory.** Uncertain extraction results never enter the official register silently.
- **Student input is a proposal, not a record.** A student submission is stored as `pending`; only an officer approval writes it to the register.
- **Works without AI APIs.** Extraction is deterministic, rule-based, and auditable. No paid AI required.
- **Read-only w.r.t. Gmail.** The system only reads emails — it never sends, deletes, or modifies them.
- **Never hardcode secrets.** OAuth credentials and tokens come from environment variables; tokens are encrypted at rest.
- **Modular architecture.** SQLite today, PostgreSQL tomorrow — change one config value.

## Tech stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2.0, SQLite |
| Validation | Pydantic 2 |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Charts | Recharts |
| Email parsing | Python stdlib `email`, BeautifulSoup 4 |
| PDF extraction | pdfplumber (PyPDF2 fallback) |
| DOCX extraction | python-docx |
| Gmail API | google-api-python-client, google-auth, google-auth-oauthlib |
| Token encryption | cryptography (Fernet) |
| Excel | pandas, openpyxl |
| Outbound email | smtplib (selection / offer notifications) |
| Tests | pytest (179 locally, 184 in CI) |

## Project structure

```
placement-sync/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # auth, emails, extraction, records, audit, backup, reports,
│   │   │                     # student_portal, verification, drive, analytics, bulk_import,
│   │   │                     # students, public, policy
│   │   ├── core/             # config, database, logging, security, migrations
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic schemas
│   │   └── services/         # classification, email, excel, extraction, gmail, attachment,
│   │                         # analytics, reports, bulk_import, notification, roster, audit_chain,
│   │                         # offer_policy, student_link
│   ├── alembic/              # migration environment + versions/
│   ├── alembic.ini
│   ├── tests/                # 179 local tests (184 in CI)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/            # Dashboard, Inbox, Review, Verification, Students, Register,
│   │   │                     # Drives, Offers, Analytics, InstitutionReport, Reports, Audit,
│   │   │                     # Backup, Settings, PublicStats, StudentLogin, StudentPortal
│   │   ├── components/       # Layout, Panel, Modal, OfferStatusBadge
│   │   ├── hooks/            # useNotifications (server inbox + WebSocket)
│   │   ├── services/         # Axios clients (staff + student)
│   │   └── types/            # TypeScript types
│   └── package.json
├── sample_emails/            # Fictional .eml files for testing
├── docs/
│   ├── architecture.md       # Detailed architecture & design decisions
│   └── deployment.md         # Deployment guide
├── .env.example              # Copy to .env and configure
├── .gitignore
└── README.md
```

## Screenshots / Pages

| Page | Purpose |
|------|---------|
| **Dashboard** | Quick actions, upcoming offer deadlines, placement statistics, Recharts charts (branch, company, package), filters |
| **Email Inbox** | Upload `.eml` or fetch from Gmail, view processing status |
| **Review Queue** | Original email + extracted students, approve/edit/reject |
| **Verification** | Student submissions (with per-row one-offer policy preview and audited override/reject dialogs), offer letters and student accounts awaiting an officer decision |
| **Students** | Roster search/filter, CSV/Excel import with dry-run preview, master data edit, placement history |
| **Placement Register** | Searchable table of approved records with debounced filters, offer-status filter, Excel export, and officer-only corrections (audited and student-notified) |
| **Offers & Policy** | One-offer / dream-offer policy controls, lifecycle KPIs and breakdowns, upcoming deadlines, offer status editor |
| **Drives** | Drive creation with eligibility rules, inline lifecycle status and edit controls, and per-drive application pipeline |
| **Analytics** | Trends, package bands, branch averages, repeat recruiters, funnel, year comparison |
| **Institution Report** | Cohort report with year filter, KPI cards, offer outcomes, branch/recruiter tables, PDF download |
| **Reports** | PDF register / company / branch reports |
| **Audit Log** | Change history, summary counts, SHA-256 hash-chain integrity verification |
| **Public stats** | `/stats` — unauthenticated page showing aggregate placement numbers and offer outcomes only |
| **Backup** | Database & Excel backup download, restore instructions |
| **Settings** | Academic year, Excel path, Gmail connection |
| **Student portal** | `/student` — overview with accept/decline offer actions, submit placement, track applications, apply to drives and withdraw/re-apply while registration is open, upload offer letters, and a notifications tab with filters, mark-unread, clear-read and unread counter |

## Quick start

### Prerequisites

- Python 3.12+
- Node.js 18+ and npm

### 1. Clone

```bash
git clone https://github.com/JosephJonathanFernandes/placementsync-mis.git
cd placementsync-mis
```

### 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy ..\.env.example .env
# Set SECRET_KEY in .env (generate one with):
#   .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
# Add GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET there too if you use Gmail.
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The backend creates `placement_sync.db` on first start and exposes the API at `http://127.0.0.1:8000`. Visit `http://127.0.0.1:8000/health` to confirm it's running, and `http://127.0.0.1:8000/docs` for the interactive API.

Startup applies any pending Alembic migrations, so a fresh clone and an
existing database both come up on the current schema. If the database is behind
the code, the app refuses to start and names the missing columns — see
[Schema migrations](docs/deployment.md#schema-migrations).

If `SECRET_KEY` is left at its placeholder in development, the app generates an
ephemeral key and logs a warning — sessions then do not survive a restart. In
`APP_ENV=production` startup refuses to run without an explicit key.

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173 (proxies /api to backend)
npm run build        # production build
```

The dev server proxies `/api` to `http://127.0.0.1:8000`, and the notification
WebSocket URL is derived at runtime (override with `VITE_WS_URL` if the backend
lives on another host).

### 4. First sign-in

1. Create the first admin account with `POST /api/auth/register` (for example
   from Swagger at `http://localhost:8000/docs`):
   `{"username": "...", "email": "...", "password": "...", "role": "admin"}`.
   The first registered user always becomes the admin and needs no token.
   After that, `POST /api/auth/register` requires an admin's bearer token (in
   Swagger, sign in, then use **Authorize** with the token) to add further
   accounts; listing, updating and deleting accounts uses the admin-only
   `/api/auth/users` endpoints.
2. Open `http://localhost:5173/login` and sign in with that username **or**
   email address and password.
3. Students register themselves at `/student/login`.
4. Until an officer verifies a student's roll number in **Verification → Student
   accounts**, that student can browse drives but cannot submit a placement.

## Running the tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

**184 tests** covering classification, extraction (paragraphs, bullets, HTML tables, forwarded emails, missing fields), Excel generation, database insertion, duplicate detection, approval workflow, audit logs, backup, error handling, student portal submissions and approvals, drive eligibility, analytics aggregation, bulk import aliasing, PDF reports, roster import/dry-run/validation, institution report cohort calculations and public aggregates, audit hash-chain linking and tamper detection, offer lifecycle statuses, one-offer/dream-offer policy enforcement and overrides, verification-queue policy previews, student policy previews, offer analytics, username-or-email staff login, admin-gated staff registration, WebSocket notification handshakes and verification events, persistent notification inbox scoping/read state, deduplicated deadline reminders (offer bands, drive eligibility and applied-student exclusion), Phase 27 register corrections with audit + student notice, drive validation/withdrawal/re-apply, inbox category filters/unread toggle/clear-read scoping, migration integrity (including the audit backfill, Phase 24 defaults and persistent notifications) and PostgreSQL compatibility.

Locally the suite reports `179 passed, 5 skipped`: the live PostgreSQL checks need a server and skip without one. CI points `TEST_DATABASE_URL` at its PostgreSQL 15 service and also runs a migration up → down → up cycle, so all 184 run there.

## Changing the schema

`alembic upgrade head` (also run at startup) is the only way a real database
changes shape. After editing a model:

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "add student linkedin url"
# read the generated file in alembic/versions/ before applying it
.\.venv\Scripts\python.exe -m alembic upgrade head
```

`tests/test_migrations.py` diffs a fully migrated database against the models,
so a model change without a matching revision fails the suite instead of
surfacing as a 500 in production.

## Roles and the two sign-in pages

| Role | Where to sign in | Can do |
|------|------------------|--------|
| `admin` | `/login` | Everything, including user management |
| `placement_officer` | `/login` | Review, verification, drives, bulk import, roster import/edits, analytics, institution report, reports |
| `viewer` | `/login` | Read-only register, roster, analytics, reports and PDF exports |
| Student | `/student/login` | Track applications, apply to drives, submit placements, upload offer letters |

Students use a separate token (`placementsync_student_token`) and a separate API client, so a student session can never be used to call staff endpoints — and a staff token can never be used to act as a student.

### The student → register path

```
Student submits a placement
        │
        ▼
placement_records.approval_status = "pending"   ← not in the register, not in Excel
        │
        ▼
Officer opens Verification → Student submissions
        │
        ├── Approve → approval_status = "approved" → register, Excel export, analytics
        └── Reject  → approval_status = "rejected" → student sees the rejection
```

Bulk CSV/Excel import is the exception: an officer uploading a file *is* the human approval step, so those rows are stored as `approved` and audit logged with `action="bulk_import"`.

### Roster, institution report and audit chain

**Student roster.** Download the CSV template from **Students → Template** (columns: `name`, `registration_number`, `branch`, `email`, `phone`, `cgpa`, `backlogs`, `academic_year`, `is_active`; common aliases like `Reg. No`, `Dept`, `Mobile`, `Batch` are accepted too). **Preview changes** runs the import as a dry run and rolls it back — nothing is written until **Commit import**. Re-imports upsert by registration number and blank cells never erase existing values. Officers can also edit master data in the student drawer; every edit is audit logged.

**Institution report.** The cohort is the student roster, optionally filtered by `academic_year`. Only approved register records count as offers, and the placement-rate denominator is every student in the cohort (inactive/alumni included), with active students shown separately. The PDF pack (`GET /api/reports/institution`) and the on-screen report read the same service, so they cannot disagree. The public page at `/stats` (`GET /api/public/placement-stats`) calls a whitelist that exposes aggregate counts, rates and recruiter names only — never a student name, registration number, email or phone.

**Audit chain.** Each `audit_logs` row stores `prev_hash` (the previous row's `entry_hash`, or 64 zeros for the first entry) and `entry_hash` = SHA-256 over the canonical JSON of `table_name, record_id, action, old_values, new_values, changed_by` plus `prev_hash`. Hashes are assigned in a SQLAlchemy `before_flush` hook so multiple entries in one commit link correctly. `GET /api/audit/verify` (shown on the Audit Log page) recomputes the whole chain and returns `valid`, `total_entries`, `checked_entries`, `first_invalid_id`, `reason` and `head_hash`. Copy the head hash and keep it outside the database: the chain detects edits, deletions, insertions and reordering, but truncating the newest entries can only be caught by comparing the head hash against an earlier external copy.

The Phase 23 migration (`9d2b66ed5521`) adds the roster columns and hash columns, and backfills hashes for audit rows that existed before the upgrade so a Phase 22 database verifies cleanly immediately.

### Offer lifecycle and one-offer policy (Phase 24)

**Offer lifecycle.** `approval_status` still says whether a record is in the official register; `offer_status` tracks what happened to the offer afterwards: `offered` (default for every existing and new approved record), `accepted`, `declined`, `joined` or `revoked`. A student can accept or decline their own approved offers from the portal; placement officers can set any status and edit the deadline, joining date and note from **Offers & Policy** (or via `PATCH /api/records/{id}/offer-status`). Every change is audit logged (`offer_status` for officers, `student_offer_response` for students).

**One-offer / dream-offer policy.** A singleton `placement_policies` row holds `one_offer_policy` (default **off**, so upgrading does not start rejecting submissions), `dream_offer_threshold`, `dream_offer_delta` and a note. Only approved offers in an active status (`offered`, `accepted`, `joined`) count; `declined` and `revoked` offers never block a new one. When enforcement is on and the student holds an active offer, a new offer is allowed only if:

- its package is at or above `dream_offer_threshold` (LPA), or
- its package is at least `dream_offer_delta` above the student's best current active package.

A package that cannot be parsed is blocked when an active offer exists, because the exception cannot be evaluated. The policy is checked on `POST /api/student/submissions`, on `POST /api/drives/{id}/apply` when the drive has a parseable package, and re-checked on officer approval (in case the policy or the student's other offers changed since submission). An officer can still approve a blocked submission with `override=true&reason=...`; the reason is required and the override is recorded in the audit entry (`policy_override`, `policy_override_reason`, `policy_reason`). `GET /api/policy/check?student_id=...&package=...` previews a decision. `PUT /api/policy` is officer-only and audited.

**Offer analytics.** `GET /api/analytics/offers` (optional `academic_year`) returns offer counts by status, counts of students who accepted or joined, student-based acceptance and joining rates, branch and company breakdowns, and upcoming deadlines for active offers (soonest first, 20 rows). The institution report and public stats include the same `offer_lifecycle` aggregate, and the institution PDF has an **Offer Outcomes** section. Rates count each student once even if they hold several offers.

**Migration.** `b7c1e4a92f30` creates `placement_policies` and adds the six offer columns to `placement_records`; existing rows receive `offer_status='offered'` via the server default and the policy row is created lazily on first use with enforcement off.

### Policy-aware verification and student preview (Phase 25)

**Verification queue.** `GET /api/verification/submissions` adds a `policy` preview to every pending row (`one_offer_policy`, `allowed`, `reason`, `best_current_package`, `active_offer_count`); approved rows carry `policy: null`. The Verification page shows a "Policy OK" or "Policy block" badge and the reason inline. Blocked rows expose **Override & approve**, which opens a dialog requiring an override reason before calling `approve?override=true&reason=...`; a 409 from a stale queue also opens the same dialog instead of showing a bare error. Rejections now use a dialog with an editable reason that is stored in the audit log.

**Student preview.** `GET /api/student/offer-policy?package=...` evaluates the same `evaluate_offer` rule used by submission and approval and returns `register_linked` plus the decision, the student's active offers and the current policy. Accounts not yet linked to the register get a clear `register_linked: false` answer. The student submit form debounces the package field, shows the live allowed/blocked result and policy note, and disables submit when the entered package would be blocked.

**Dashboard and navigation.** The dashboard fetches offer analytics and verification counters alongside the placement stats (via `Promise.allSettled`, so a viewer without officer scope still sees stats) and adds quick-action cards and an **Offer deadlines** panel with the five soonest deadlines. The app shell groups navigation into Workflow / Records / Insights / System, adds a mobile slide-over menu with backdrop and route-close, fetches the signed-in user's username and role for the header chip, and turns notifications into a toggleable dropdown with an empty state, live status dot and **Mark all read**.

### Persistent notifications and deadline reminders (Phase 26)

**Durable inbox.** `notifications` rows belong to exactly one recipient — a staff user (`recipient_user_id`) or a portal student (`recipient_student_id`) — enforced by a check constraint. `GET /api/notifications` and `/unread-count` accept either token type and scope every query to the caller; `POST /api/notifications/{id}/read` and `/read-all` update only the caller's rows (another user's id returns 404). `POST /api/notifications/reminders/run` is officer-only and accepts an optional `as_of` ISO timestamp for previews/tests. A unique `dedupe_key` makes reminder scans idempotent.

**What creates notifications.** Inside the same transaction as the event, the backend writes staff copies (excluding the acting officer) for new submissions, approvals/rejections, offer responses, uploaded/verified/rejected offer letters and drive applications, plus a student copy for approval, rejection, offer-letter verification/rejection and account verification. Because each officer gets their own row, read state is per person; the existing WebSocket event still triggers an immediate inbox refresh for connected staff, and the bell also polls once a minute so reminders created by the scheduler appear without a reload. Students have no WebSocket and poll the same endpoints from the portal.

**Deadline scanner.** `app/services/reminder_service.py` checks approved offers still in `offered` status with an `offer_deadline`, and scheduled/ongoing drives with a `registration_end`. Each deadline maps to a band (`7d`, `3d`, `1d`, `today`, `overdue`) and each band notifies once per recipient. Offer reminders go to all active officers plus the linked portal student (matched by normalised roll number). Drive registration reminders are sent to the same officers and to verified, active students who satisfy the drive's branch/year/CGPA rules and have not applied; an overdue drive notifies staff only. The scanner runs daily at `REMINDER_HOUR:REMINDER_MINUTE` (default 08:00 local server time) and once at startup through APScheduler; set `REMINDERS_ENABLED=false` to disable it. The student portal gets a Notifications tab with an unread badge and per-item/mark-all read actions.

**Migration.** `d4f2a8c1b6e9` creates `notifications` with its recipient check constraint, dedupe unique constraint and inbox indexes. There is no backfill.

### Register corrections, drive lifecycle and inbox controls (Phase 27)

**Register corrections.** `PATCH /api/records/{id}` (placement officer or admin) edits only `job_role`, `package`, `selection_date` and `status` on an approved record. Omitted fields are untouched, explicit `null` or blank optional text clears a field, an empty payload or a no-op update is rejected with 400, blank status is rejected, and the existing `(student, company, job_role)` uniqueness rule returns 409 on conflict. `approval_status`, student/company links and offer fields cannot be changed through this route, so corrections never bypass the verification gate. Each accepted change writes an `AuditLog` row (`action="correct"`, old/new JSON) and notifies the linked portal student (`record_corrected`, category `verification`).

**Register filters and export.** The Register page debounces company/branch/status filters, adds an offer-status filter, shows a filtered record count and clear button, and passes the active filters to `GET /api/records` and `GET /api/excel/export` (which now also accepts `offer_status`). Officers get an Edit dialog prefilled from the row that sends only changed fields; viewers and students never see it, and the API enforces the same role boundary.

**Drive lifecycle and withdrawal.** Drive schemas validate `status` (`scheduled`, `ongoing`, `completed`, `cancelled`), `job_type` (`full_time`, `internship`, `both`) and a non-blank `company_name`. Drive create/update, application create/stage changes/withdrawals now write audit rows (application stage changes also notify the student). Students can withdraw with `DELETE /api/drives/{drive_id}/applications/me` while the drive is scheduled/ongoing, registration is still open and no final decision (`selected`/`rejected`) exists; withdrawal deletes the application row so re-applying is allowed, logs `action="withdraw"` and notifies staff (`drive_application_withdrawn`). The Drives page adds an inline status selector and a full edit dialog; the student portal shows applied status with a Withdraw button and disables Apply once registration closes.

**Inbox controls.** `GET /api/notifications` accepts `category` alongside `unread_only`, `POST /api/notifications/{id}/unread` moves a row back to unread (clearing `read_at`), and `DELETE /api/notifications/read` permanently deletes only the caller's read rows and returns `{deleted, unread}`. Every endpoint stays scoped through the existing token-aware query, so one user can never see or mutate another's notifications. The staff bell adds All/Unread/Verification/Offers/Drives chips, per-item read/unread toggle, Clear read and Show all; the student Notifications tab adds the same filters, mark-unread, clear-read and server-backed Load more.

**Migration.** Phase 27 adds no schema change; it is a code-only upgrade from `d4f2a8c1b6e9`.

## Gmail OAuth setup (Phase 2+)

1. Create a Google Cloud project and OAuth 2.0 credentials (Web application).
2. Add `http://localhost:8000/api/auth/gmail/callback` as an authorized redirect URI.
3. Copy `.env.example` to `.env` and set:
   - `GOOGLE_CLIENT_ID`
   - `GOOGLE_CLIENT_SECRET`
4. Start the backend, go to **Settings → Connect Gmail account**, and authorize.

The app requests only `gmail.readonly` — it never sends, deletes, or modifies emails.

## API overview

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/api/emails/upload` | Upload `.eml` file |
| `GET` | `/api/emails` | List emails |
| `POST` | `/api/extraction/run/{id}` | Run extraction on an email |
| `GET` | `/api/extraction/pending` | List pending review results |
| `POST` | `/api/extraction/{id}/approve` | Approve extraction (writes to DB) |
| `POST` | `/api/extraction/{id}/reject` | Reject extraction |
| `GET` | `/api/records` | List approved placement records (filters: company, branch, status, offer_status) |
| `PATCH` | `/api/records/{id}` | Correct an approved record's role/package/selection date/status (officer only, audited, notifies student) |
| `GET` | `/api/records/stats` | Dashboard statistics with filters |
| `PATCH` | `/api/records/{id}/offer-status` | Update an approved offer's lifecycle status (officer only) |
| `GET` | `/api/policy` | Current one-offer / dream-offer policy |
| `PUT` | `/api/policy` | Update the offer policy (officer only, audited) |
| `GET` | `/api/policy/check` | Preview whether a candidate offer passes the policy (officer only) |
| `GET` | `/api/excel/export` | Download placement register Excel |
| `GET` | `/api/auth/gmail/authorize` | Get OAuth URL |
| `GET` | `/api/auth/gmail/status` | Gmail connection status |
| `POST` | `/api/auth/gmail/disconnect` | Disconnect Gmail |
| `GET` | `/api/gmail/messages` | List placement-related Gmail messages |
| `POST` | `/api/gmail/process` | Fetch & process new Gmail messages |
| `GET` | `/api/audit` | Audit log entries |
| `GET` | `/api/audit/verify` | Verify the audit hash chain |
| `POST` | `/api/backup/database` | Download DB backup |
| `POST` | `/api/backup/excel` | Download Excel backup |
| `GET` | `/api/reports/placement` | PDF placement register (filterable) |
| `GET` | `/api/reports/company/{name}` | PDF company report |
| `GET` | `/api/reports/branch/{name}` | PDF branch report |
| `GET` | `/api/reports/institution` | PDF institution report pack (optional `academic_year`) |
| `GET` | `/api/students` | Search / list the student roster |
| `GET` | `/api/students/template` | Download a CSV roster import template |
| `POST` | `/api/students/import` | Import students from CSV/XLSX (`dry_run=true` previews, officer only) |
| `GET` | `/api/students/{id}` | Student master data and placement history |
| `PUT` | `/api/students/{id}` | Update student master data (officer only) |
| `GET` | `/api/analytics/institution` | Institution-wide cohort report (officer only) |
| `GET` | `/api/analytics/offers` | Offer lifecycle analytics and deadlines (officer only) |
| `GET` | `/api/notifications` | My durable notifications (staff or student token; `unread_only`, `category`, `limit`, `offset`) |
| `GET` | `/api/notifications/unread-count` | My unread notification count |
| `POST` | `/api/notifications/{id}/read` | Mark one of my notifications read |
| `POST` | `/api/notifications/{id}/unread` | Mark one of my notifications unread |
| `POST` | `/api/notifications/read-all` | Mark all of my notifications read |
| `DELETE` | `/api/notifications/read` | Delete all of my read notifications (returns deleted and unread counts) |
| `POST` | `/api/notifications/reminders/run` | Run the deadline reminder scan now (officer only; optional `as_of`) |
| `WS` | `/api/notifications/ws?token=...` | Real-time staff event stream |
| `GET` | `/api/public/placement-stats` | Public aggregate-only placement stats (no auth) |
| `POST` | `/api/auth/student/register` | Create a student portal account |
| `POST` | `/api/auth/student/login` | Student sign-in (returns a student-typed JWT) |
| `GET` | `/api/student/dashboard` | Personal placement statistics |
| `POST` | `/api/student/submissions` | Submit a placement for verification |
| `GET` | `/api/student/official-records` | Own approved register records |
| `GET` | `/api/student/offer-policy` | Preview the one-offer policy for a candidate package |
| `POST` | `/api/student/offers/{id}/respond` | Accept or decline one of your approved offers |
| `POST` | `/api/student/offer-letters` | Upload an offer letter |
| `GET` | `/api/student/verify/{code}` | Public offer letter verification |
| `GET` | `/api/verification/summary` | Pending-work counters |
| `GET` | `/api/verification/submissions` | Pending submissions with a per-row offer policy preview |
| `POST` | `/api/verification/submissions/{id}/approve` | Approve a submission into the register (re-checks offer policy; `override=true&reason=...` overrides) |
| `POST` | `/api/verification/submissions/{id}/reject` | Reject a submission |
| `POST` | `/api/verification/offer-letters/{id}/verify` | Verify an offer letter |
| `POST` | `/api/verification/students/{id}/verify` | Verify a student account |
| `GET` | `/api/drives` | List placement drives |
| `POST` | `/api/drives` | Create a drive (officer; validated status/job type/company) |
| `PUT` | `/api/drives/{id}` | Update a drive's details or lifecycle status (officer, audited) |
| `POST` | `/api/drives/{id}/apply` | Apply to a drive (student, eligibility checked) |
| `DELETE` | `/api/drives/{id}/applications/me` | Withdraw my application while registration is open (student, audited, notifies staff) |
| `PATCH` | `/api/drives/{id}/applications/{appId}` | Advance an application (officer, audited, notifies student) |
| `GET` | `/api/analytics/dashboard` | Placement analytics |
| `GET` | `/api/analytics/funnel` | Application funnel |
| `GET` | `/api/bulk-import/template` | Download a CSV import template |
| `POST` | `/api/bulk-import/csv` | Import approved records from CSV |

## Sample emails

`sample_emails/` contains fictional `.eml` files covering:

- `selection_simple.eml` — simple paragraph, two students
- `selection_bullets.eml` — bullet list with reg numbers & branches
- `selection_html_table.eml` — HTML table with two students
- `forwarded_selection.eml` — forwarded selection announcement
- `shortlist_only.eml` — shortlisted candidates (correctly NOT approvable)

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for detailed design decisions, data flow, database schema, and limitations.

## Roadmap

- [x] Phase 1 — MVP: `.eml` upload, extraction, review, Excel
- [x] Phase 2 — Gmail OAuth & automatic email processing
- [x] Phase 3 — PDF/DOCX attachment extraction
- [x] Phase 4 — Dashboard analytics with Recharts
- [x] Phase 5 — Audit logs, backup/recovery, error handling
- [x] Phase 6 — Docker, Docker Compose, GitHub Actions CI, PostgreSQL support, deployment guide
- [x] Phase 7 — JWT auth, role-based access control, security headers
- [x] Phase 8 — Attachment pipeline, scheduler and bulk operations
- [x] Phase 9 — OpenAPI docs, WebSocket notifications, PDF reports
- [x] Phase 10 — Report filters and register exports
- [x] Phase 11 — Student self-service portal, offer-letter verification
- [x] Phase 12–15 — Gmail extraction hardening, API docs, templates, dashboard cards, filter bar
- [x] Phase 16–17 — Bulk import, Gmail API, outbound email, security headers
- [x] Phase 18–20 — Advanced analytics dashboard
- [x] Phase 21 - Portal ↔ register integration, officer verification queue, drives, analytics UI, bulk-import hardening
- [x] Phase 22 - Alembic migrations, startup schema verification, drift guard in tests (125 tests)
- [x] Phase 23 - Student roster master data + import, institution report pack + public stats, tamper-evident audit hash chain (153 tests)
- [x] Phase 24 - Offer lifecycle tracking, one-offer / dream-offer policy with audited overrides, offer analytics + deadlines (166 tests)
- [x] Phase 25 - Policy-aware verification dialogs, live student policy preview, dashboard command center, responsive navigation and notification UX (174 tests)
- [x] Phase 26 - Persistent staff/student notifications, durable inbox API, daily offer and drive deadline reminders, student notifications tab (179 tests)
- [x] Phase 27 - Register corrections with audit trail + student notice, debounced/offer-status register filters and filtered Excel export, drive validation/lifecycle/edit controls and student withdrawal + re-apply, inbox category/unread filters, mark-unread, clear-read and load-more (184 tests)

### Verified-not-stubbed

Before Phase 21 the repository contained several routes that imported cleanly but
failed on first call (a shadowed `fastapi.status`, an undefined `StudentUser`
import, a bulk-approve path that referenced a variable it never defined,
non-portable SQL that only worked on SQLite). All of these are fixed and covered
by tests.

The same review found two problems that unit tests structurally could not catch,
because they only appear when the app is a real server:

- **`uvicorn app.main:app` crashed on startup** — `validate_settings` was called
  but never imported. `TestClient(app)` without a context manager skips startup
  handlers, so the whole suite passed while the documented run command was broken.
  `tests/test_startup.py` now boots through the real lifespan.
- **The production frontend container served a broken app** — its nginx had no
  `/api` proxy (every request 404'd) and no SPA fallback (refreshing `/student`
  404'd). `frontend/nginx.conf` fixes both and is copied into the image.

Verification performed against a live `uvicorn` process, not just the test client:
a 32-step HTTP journey (bootstrap admin → student register → unverified submit
blocked → officer verifies → submit → duplicate blocked → approve → record in
register → audit entry → analytics → PDF → drive apply → stage change → bulk
import dedupe → public offer-letter verification) passes end to end.

## Deployment

See [`docs/deployment.md`](docs/deployment.md) for complete deployment instructions.

**Quick deploy with Docker Compose:**

```bash
git clone https://github.com/JosephJonathanFernandes/placementsync-mis.git
cd placementsync-mis
cp .env.example .env
# Edit .env: at minimum set SECRET_KEY, and APP_ENV=production for a real deployment
docker compose up -d --build
```

Then open `http://localhost`. nginx proxies `/api` (including the notification
WebSocket) to the backend and falls back to `index.html` for SPA routes, so
`http://localhost/student` works on a hard refresh as well as in-app.

Backups and the Excel register live in named Docker volumes:

```bash
docker compose cp backend:/app/exports/placement_register.xlsx .
# or simply use GET /api/excel/export from the UI
```

`SECRET_KEY` matters in Docker: with `APP_ENV=production` the container refuses
to start without an explicit key, and with the placeholder in development every
restart invalidates existing sessions.

## License

Internal college placement tool — no license specified.

---

**PlacementSync** — Automate data entry, not blind trust. Every placement record is human-verified before it enters the official register.