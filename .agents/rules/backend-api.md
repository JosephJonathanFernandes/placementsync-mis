---
trigger: glob
globs: "backend/app/api/**, backend/app/schemas/**, backend/app/services/**, backend/app/main.py"
description: "FastAPI route, service, auth-dependency, audit, and notification conventions for PlacementSync."
---

# Backend and API rules

- Routes stay thin: auth dependency, validation, service call, audit /
  notification, response. Business logic belongs in `app/services/`, and
  request/response models in `app/schemas/` (Pydantic v2).
- Auth comes from `app/api/deps.py` (`CurrentUser`, `PlacementOfficerUser`,
  `AdminUser`, `StudentUserDep`, `AnyUser`). Never decode tokens inside a route.
  The WebSocket endpoint is the exception: it authenticates via
  `get_current_user_ws` and must take `db: Session = Depends(get_db)` — never
  call the session factory from async code.
- Register every new router in `app/main.py` with `app.include_router(...)` and
  leave the existing TrustedHost/CORS setup intact.
- Register, offer, and policy state changes append an `AuditLog` row with
  `table_name`, `record_id`, `action`, JSON `old_values`/`new_values`, and
  `changed_by`. Hash fields are automatic.
- Notify through `background_tasks.add_task(notify_verification_event, ...)`
  (which calls `manager.broadcast`). Never await WebSockets inside sync routes,
  and never construct a second connection manager.
- Student-facing endpoints return only the caller's data. Staff account
  management under `/api/auth/users` stays `AdminUser`-only.
- `POST /api/auth/register` is open only while no users exist; afterwards it
  requires an admin bearer token. `POST /api/auth/login` accepts a username or a
  case-insensitive, trimmed email. Don't weaken either behavior.
- Classification, extraction, and policy are deterministic Python. No external
  AI/LLM calls, and no hardcoded secrets or environment-specific URLs.
- Schema changes follow the `database-migrations` rule and the
  `schema-migration` skill.
