---
name: verification-policy-flow
description: Safely change PlacementSync's student submission → officer verification → official register flow, offer lifecycle, one-offer/dream-offer policy, audit entries, or the related notifications and screens. Use when editing student_portal.py, verification.py, offer_policy.py, offer models, or the Verification/Offers/StudentPortal pages. Don't use for unrelated areas such as Gmail ingestion, Excel export, or reports.
---

# Verification and offer-policy flow

Core invariant: **nothing a student submits enters the official register until a
placement officer approves it.** Preserve that in every change.

## Flow map

1. `POST /api/student/submissions` — `backend/app/api/routes/student_portal.py`
   - Requires a verified student (`StudentUser.is_verified`); unverified → 403.
   - Resolves or creates the roster `Student` via `find_register_student`.
   - Duplicate same company + role for that student → 409.
   - Calls `evaluate_offer(db, student_id, package)`; blocked → 400
     `"One-offer policy: ..."`.
   - Inserts `PlacementRecord(approval_status="pending")`, commits, then
     broadcasts `new_submission` through `notify_verification_event` in a
     background task.
2. `GET /api/student/offer-policy?package=...` — student preview. It must call
   the same `evaluate_offer` and expose only the caller's own offers.
3. `GET /api/verification/submissions` — officer queue with a `_policy_preview`
   per pending record, so the UI can warn before approval.
4. `POST /api/verification/submissions/{id}/approve` —
   - Officer/admin only (`PlacementOfficerUser`).
   - Re-evaluates the policy at approval time (the policy or other offers may
     have changed since submission).
   - Blocked without `override=true` → 409 `"One-offer policy: ..."`.
   - `override=true` with an empty `reason` → 400. A valid override writes
     `policy_override`, `policy_override_reason`, and `policy_reason` into the
     audit entry.
   - Sets `approval_status="approved"`, `approved_at`, `approved_by`; writes
     `AuditLog(action="approve")`; broadcasts `submission_approved`.
5. `POST /api/verification/submissions/{id}/reject` — sets `rejected`, writes
   `AuditLog(action="reject")` with the reason, broadcasts
   `submission_rejected`.
6. Offer lifecycle — `backend/app/services/offer_policy.py`
   - Statuses: `offered → accepted | declined | joined | revoked`.
   - Only approved records with `offer_status` in `("offered", "accepted",
     "joined")` count as active offers. Pending submissions never block.
   - Policy singleton `PlacementPolicy(id=1)`, created lazily with `flush()`; the
     caller commits.
   - `dream_offer_threshold` / `dream_offer_delta` define the exception. If the
     new package cannot be parsed while an active offer exists, it is blocked.
   - Always change status through `apply_offer_status` so officer and student
     paths write identical audit rows.

## Rules when editing

- Keep the policy check at **both** submission and approval; a preview is not
  enforcement.
- Never let a pending or rejected record reach Excel, analytics, institution
  reports, or the register list.
- Audit writes are mandatory for approve/reject/override/status changes. The
  hash chain is automatic — do not compute or set hashes.
- Keep backend messages and UI validation in sync. `Verification.tsx` requires a
  non-empty override reason; `StudentPortal.tsx` shows the policy preview. If a
  detail string changes, update tests and UI copy together.
- Student-facing payloads expose only the caller's data (profile, own offers,
  own submissions); officer endpoints are the only place to see everyone.
- Notifications are best-effort: `manager.broadcast` after commit via a
  background task. The bell is in-memory and misses events while disconnected;
  never make a database write depend on WebSocket delivery.

## Tests to run

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests/test_student_portal.py tests/test_offers.py tests/test_audit_chain.py tests/test_notifications.py -q
..\.venv\Scripts\python.exe -m pytest tests/ -q --no-header
```

Then `npm run build` if the Verification, Offers, or StudentPortal UI changed,
and follow `verify-changes` for a live walkthrough: submit → approve/override →
reject, then check the register, offers, and audit chain.
