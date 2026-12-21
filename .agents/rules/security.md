---
trigger: model_decision
description: "Apply when changing authentication, JWTs, roles/permissions, Gmail OAuth, secret or environment configuration, file uploads, or any security-sensitive behavior in PlacementSync."
---

# Security rules

- Never commit secrets or real credentials. `.env` is local and ignored; use
  `SECRET_KEY` from the environment. `validate_settings()` must keep failing
  hard in `APP_ENV=production` when keys are placeholders or missing.
- Gmail OAuth uses `gmail.readonly` only. Never request or store Gmail
  passwords, and never broaden scopes to send/modify mail. Access and refresh
  tokens are encrypted at rest with `app/core/security.py` (Fernet derived from
  `SECRET_KEY`); never store them in plaintext.
- JWT checks must reject inactive users and cross-role tokens (staff token vs
  `user_type="student"`). Reuse `app/api/deps.py` rather than reimplementing
  validation.
- Uploads: validate type and size before parsing, cap offer letters at the
  configured limit (nginx allows 12 MB for a 10 MB cap), and never use a
  user-supplied filename as a filesystem path.
- Global handlers in `app/main.py` must not leak stack traces or raw SQL
  errors. Keep `DEBUG=false` and a real `SECRET_KEY` in production.
- Public endpoints (`/health`, `/api/public/*`) expose aggregates only — no
  student-level records, emails, or roll numbers.
- Add regression tests for security behavior in `backend/tests/test_security.py`,
  `test_auth_login.py`, `test_gmail_oauth.py`, and `test_error_handling.py`.
