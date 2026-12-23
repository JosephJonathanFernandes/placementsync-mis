---
trigger: glob
globs: "frontend/src/**, frontend/vite.config.ts, frontend/nginx.conf, frontend/tailwind.config.js"
description: "React 18 + TypeScript + Vite + Tailwind conventions and staff/student token separation for PlacementSync."
---

# Frontend rules

- All HTTP goes through `frontend/src/services/api.ts`: `api` uses the staff
  bearer token, `studentApi` uses the student token, and `publicApi` is
  unauthenticated. No direct axios/fetch calls in pages.
- Staff token key is `placementsync_token`; the student session uses
  `placementsync_student_token` plus the stored profile. Never pass one token
  type to the other's endpoints.
- New pages go in `frontend/src/pages/` and are registered in `App.tsx`
  (`<StaffPage>` wrapper for staff routes). Add navigation in `Layout.tsx`
  under `NAV_GROUPS` (Workflow, Records, Insights, System). `/login`, `/stats`,
  and `/student/login` remain public.
- TypeScript is strict: `npm run build` runs `tsc && vite build`; there is no
  lint or frontend test script. Keep `src/types/index.ts` aligned with backend
  schemas and avoid `any`.
- Reuse existing UI primitives (`Panel`, `Modal`, `OfferStatusBadge`) and
  Tailwind patterns; charts use Recharts. Keep layouts responsive — mobile
  navigation lives in `Layout.tsx`.
- Vite proxies `/api` to `http://127.0.0.1:8000` and answers on
  `localhost:5173` (IPv6). Smoke-test with `localhost`, not `127.0.0.1`.
- Docker nginx (`frontend/nginx.conf`) must keep the `/api` proxy (including
  the WebSocket upgrade) and the SPA history fallback.
- The notification WebSocket URL is derived at runtime (`VITE_WS_URL`
  overrides). The bell reads the durable inbox API and treats the WebSocket as
  a refresh signal; polling covers reconnects and disconnected periods.
- Never display another student's data, and never hardcode a base URL other
  than `/api`.
