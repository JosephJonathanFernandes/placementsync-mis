---
description: Run the backend test suite and frontend production build, then report failures
---

Follow the `verify-changes` skill (`.agents/skills/verify-changes/SKILL.md`).

Run, in order, from the repository root:

1. Backend: `cd backend`, then
   `..\.venv\Scripts\python.exe -m pytest tests/ -q --no-header` (use `python`
   only if the repo-root `.venv` is absent).
2. Frontend: `cd ..\frontend` (or `cd frontend` from the repo root), then
   `cmd /c "npm run build"` on Windows (or `npm run build` elsewhere).

If `$ARGUMENTS` names a test file, module, or side (`backend` / `frontend`),
narrow the run accordingly. Do not fix failures unless asked: report the exact
failing test names, assertion messages, and TypeScript errors. State the
expected local baseline (`169 passed, 5 skipped`; 174 with `TEST_DATABASE_URL`)
and whether the observed result matches.
