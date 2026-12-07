# Project Progress

## Current state (2026-12-07)

- Phases 1–7: implemented and verified locally.
- Phase 8: test suites and production artifacts done; Playwright and all deployment work outstanding.
- AWS: none accessed or provisioned. Images use local object storage (owner instruction, ADR-005).
- Deployment: not performed. Git: initial commit `2dad222` pushed to `main` on GitHub (code-azeemahmad/dwbi-reporting-app, public) on 2026-12-07.

## Verification evidence (latest run)

| Check | Command | Result |
|---|---|---|
| Backend lint/format | `docker compose exec backend sh -c "ruff check . && ruff format --check ."` | clean |
| Backend tests | `docker compose exec backend pytest -q` | 416 passed |
| Migrations | `alembic upgrade head`, `downgrade base`, `upgrade head`, `alembic check` | round-trip OK, no drift |
| API journey | `docker compose exec -T backend python scripts/smoke_test.py` | 35 checks passed |
| Frontend | `npm run typecheck`, `npm run lint`, `prettier --check` | clean |
| Frontend unit tests | `npm test` (Node 22) | 27 passed |
| Frontend build | `npm run build` | success, 15 routes |
| Prod compose | `docker compose -f compose.prod.yaml config -q` (dummy env) | valid |

## Security review (2026-12-07)

Fixed, each with a regression test (`backend/tests/test_security_regressions.py`, `frontend/src/features/auth/login-form.test.ts`):
- HIGH: officer could lower priority / change category to bypass chairman approval.
- MEDIUM: reassigned maintenance staff kept access to the issue and internal comments.
- MEDIUM: login limiter bypass via spoofed `X-Forwarded-For` (Nginx now overwrites it; per-account limit added).
- MEDIUM: open redirect via backslash/tab variants of the login `next` parameter.
- LOW: non-ASCII file token caused a 500; limiter kept idle keys forever.

Accepted / open (LOW):
- Pending-upload quota check is not atomic under parallel uploads (can slightly exceed 20).
- Two tabs refreshing at the same instant can trigger reuse detection and log the user out.
- Access JWTs remain valid up to 15 minutes after logout or password change.
- Rate limiter is per process: keep `BACKEND_WORKERS=1` until a shared store exists.
- Priority/category edits are not recorded in an audit trail (status changes are).

Also found and fixed during the stack smoke test: the object-storage volume was root-owned, so uploads failed with 500 in Docker (tests use a temp dir and missed it). The backend image now creates `/data/objects` owned by `appuser`.

## Running locally (2026-12-07)

- The frontend Docker image could not be built (npm downloads kept failing with `ECONNRESET` on this network). The UI currently runs from the production standalone build in a plain `node:22-slim` container named `facility-frontend-dev` on port 3000. Rebuild with `npm run build` after frontend changes.
- "Blank dashboard" report: the dev server compiled each route on first visit (slow over the WSL mount) behind a text-less skeleton, and Next 16's instant-navigation validation flagged every auth-gated page in the dev overlay. Fixed: production build, a visible "Loading…" state (`components/layout/shell-loading.tsx`), and `experimental.instantInsights.validationLevel: "manual-warning"`. Verified in headless Chrome for all five roles.

## UI/UX redesign (2026-12-07)

Design canvas: https://claude.ai/artifact/7CqdCxT2ELQAuEEiaeaXP3. The design system is documented in `docs/frontend/design.md`. Changes are frontend only, apart from one backend bug fix (the dashboard trend dropped the current month), which has 3 regression tests. No API, route, auth or permission changes. Not committed.

| Check | Command | Result |
|---|---|---|
| Frontend format/types/lint | `prettier --write src && tsc --noEmit && eslint .` (node:22-slim container) | clean |
| Frontend unit tests | `vitest run` | 50 passed (10 files) |
| Frontend build | `next build` | success, 15 routes |
| Backend tests | `docker compose exec -T backend pytest -q` | 419 passed |
| API journey | `docker compose exec -T backend python scripts/smoke_test.py` | 35 checks passed |
| Visual QA | headless Chromium, 5 roles plus login, 390/768/1024/1280/1440 px | no horizontal overflow, no console errors |

Not done: Playwright E2E suite (still awaiting approval), dark mode, and automated axe checks (no axe dependency added).

## Awaiting owner decision

1. Provisional ADRs: P001–P005, ADR-005 (local storage), ADR-006 (transition matrix), ADR-007 (numbering, global categories, multi-department roles, manual duplicates, 7-day delay threshold, no supporting documents, comment rules). See `docs/architecture/decisions.md`.
2. AWS: S3 adapter/IAM, EC2, DNS, TLS, deployment.
3. Product gaps: supporting documents for financial requests; reopening closed issues; email notifications.
4. Repository name `dwbi-reporting-app` vs the documented product name.

## Next action

Owner review of the provisional decisions above, then approval (or not) for Playwright E2E and AWS deployment work.
