---
name: full-stack-feature
description: Add or change a PlacementSync feature end to end across FastAPI (route, schema, service, auth dependency, router registration) and React/TypeScript (types, api.ts client, page, route, nav). Use when a task adds or modifies an API endpoint or a staff/student screen. Don't use for schema-only changes (use schema-migration) or submission/verification/policy logic (use verification-policy-flow).
---

# Full-stack feature workflow

Work backend → frontend, keeping the API contract and TypeScript types in
lockstep. Read `AGENTS.md` for commands and the matching file in
`.agents/rules/` before editing.

## 1. Backend contract

1. Add or extend schemas in `backend/app/schemas/` (Pydantic v2). Request and
   response models are explicit; don't return raw ORM objects where a schema
   exists.
2. Put business logic in `backend/app/services/` (a package such as
   `report_service/` or a module such as `offer_policy.py`). Routes in
   `backend/app/api/routes/` stay thin: auth dependency, validation, service
   call, audit/notification, response.
3. Choose the auth dependency from `backend/app/api/deps.py`: `CurrentUser` (any
   active staff), `PlacementOfficerUser`, `AdminUser`, `StudentUserDep`, or
   `AnyUser` (staff or student, with `.is_student`). Never decode JWTs in a
   route.
4. New router: `APIRouter(prefix="/api/<area>", tags=["<area>"])`, then add
   `app.include_router(<module>.router)` in `backend/app/main.py`.
5. Persist with `Session = Depends(get_db)`. If the schema changes, stop and use
   the `schema-migration` skill first.
6. State changes write an `AuditLog` (table, record id, action, JSON old/new,
   `changed_by`). User-facing notifications use
   `background_tasks.add_task(notify_verification_event, ...)`.
7. Add tests in `backend/tests/test_<feature>.py`, then run the focused file and
   the full suite.

## 2. Frontend contract

1. Add or extend types in `frontend/src/types/index.ts` to match the Pydantic
   schemas exactly (dates cross the wire as strings).
2. Add calls in `frontend/src/services/api.ts`: staff calls use `api`, student
   calls use `studentApi`, unauthenticated calls use `publicApi`. Export a
   service object (`fooService`) instead of calling axios in pages.
3. Build the page in `frontend/src/pages/<Name>.tsx`, reusing `Panel`, `Modal`,
   `OfferStatusBadge`, Tailwind patterns, and Recharts for charts.
4. Register the route in `frontend/src/App.tsx`: staff pages use `<StaffPage>`;
   `/login`, `/stats`, and `/student/login` stay public; student pages use the
   student session guard.
5. Add the sidebar entry to `NAV_GROUPS` in `frontend/src/components/Layout.tsx`
   (Workflow, Records, Insights, or System) with a lucide icon.
6. Handle loading, empty, and error states. Gate actions in the UI to match the
   backend role checks, and never send another student's data to a student
   screen.

## 3. Verify

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests/test_<feature>.py -q
..\.venv\Scripts\python.exe -m pytest tests/ -q --no-header

cd ..\frontend
cmd /c "npm run build"
```

Then follow the `verify-changes` skill for the live smoke test, docs updates,
and commit/push. If behavior described in `README.md` or
`docs/architecture.md` changed, update it in the same commit.
