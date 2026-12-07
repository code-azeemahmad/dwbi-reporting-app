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

## Supabase migration (2026-12-07, ADR-008)

Code is ready; the cutover to the Supabase project is waiting on credentials (see "Cutover steps"). Owner choices: backend-only access with RLS deny policies, keep FastAPI auth, fresh schema plus seed, images in Supabase Storage, tests stay local. Not committed.

| Check | Command | Result |
|---|---|---|
| Backend lint/format | `docker compose exec -T backend ruff check . && ruff format --check .` | clean |
| Backend tests | `docker compose exec -T backend pytest -q` | 446 passed (was 419; adds 23 Supabase storage tests and 4 schema/RLS tests) |
| Migration round trip | `alembic downgrade base && alembic upgrade head && alembic check` (test DB) | clean, no model drift |
| Local stack | backend restart (migrations into `dwbi_project`), `python -m app.cli seed --demo`, `scripts/smoke_test.py` | 35 checks passed |
| Frontend | `vitest run`, `tsc --noEmit`, `eslint .`, `prettier --check src` (node:22-slim) | 56 passed, clean |

### Applied to Supabase (project ref `kffeweexlwixwitvucum`, via the Supabase MCP)
- The schema was applied from Alembic's own offline SQL (`alembic upgrade head --sql`, plus the `CREATE SCHEMA` that `env.py` runs online) as MCP migration `dwbi_project_alembic_head_5b1d0c7e2a91`. `dwbi_project.alembic_version` = `5b1d0c7e2a91`, so a later `alembic upgrade head` from the app has nothing to run.
- Verified with SQL: 17 tables, all with RLS and the restrictive deny policy. 5 reference roles. `public` untouched (0 tables). `anon` and `authenticated` have no schema usage and no `SELECT` on `users`; `service_role` has access; tables are owned by `postgres`.
- Bucket `dwbi_project-images` created (MCP migration `dwbi_project_images_bucket`): private, 10 MiB limit, JPEG/PNG/WebP only.
- Security advisor: no findings for `dwbi_project`. Two pre-existing warnings concern `public.rls_auto_enable()` (SECURITY DEFINER, executable by anon/authenticated). That function is not this app's and was left alone (shared-instance rule: never touch `public`). Flag it to the instance owner.
- Performance advisor: INFO only. 22 unused indexes (expected on an empty database), and 11 foreign keys without a covering index (candidate for a later migration).

### Cutover completed (2026-12-07)
The app now runs against Supabase (`.env`: session pooler `DATABASE_URL`, `STORAGE_BACKEND=supabase`).
- Startup `alembic upgrade head` ran no migrations: the schema was already at head.
- Connected as `postgres` and confirmed it is the Supabase server (the `storage` schema exists).
- `python -m app.cli seed` created the admin, 1 department and 8 categories. No demo users.
- End-to-end API check (scratch script; admin login, upload, signed URL, delete): every check passed. Login and session, seeded data readable, upload into the private bucket, a Supabase signed URL serving the exact bytes as `image/png`. Tampered tokens, public-bucket URLs and unauthenticated direct reads are refused. Delete returns 204 and removes the object (verified in `storage.objects`).
- Left clean: 0 bucket objects, 0 pending uploads.

Defects found during cutover and fixed (TDD; backend suite now 447 passed):
1. Connect timeouts to the remote pooler. A new connection takes 4–14 s (DNS and TCP about 0.2 s; the rest is the TLS/SCRAM handshake and per-connection setup at about 170 ms per round trip). The 5 s `DB_CONNECT_TIMEOUT_SECONDS` default was raised to 20 s. It is paid only when the pool opens a connection.
2. Database outages surfaced as HTTP 500 and dropped the keep-alive connection. They now return 503 `database_unavailable` with `Retry-After` and log only the error type (`app/core/errors.py`; regression test in `tests/test_health.py`).
3. Deleted images stayed reachable through the CDN for up to an hour: Supabase caches signed-URL responses with the default `max-age=3600`. Uploads now set `Cache-Control: max-age=<signed URL TTL>` (300 s), confirmed in `storage.objects` metadata.
4. Test isolation: with `STORAGE_BACKEND=supabase` in the container environment, `make_settings()` would have pointed DB tests at the real bucket. Test settings now pin `storage_backend="local"` and blank Supabase credentials. No test ran against the bucket before this fix.

Foreign-key indexes: migration `664c6c2e3268` adds indexes on the 11 foreign keys the Supabase performance advisor flagged. It was checked on the test database (upgrade, `alembic check`, downgrade/upgrade round trip, 447 tests passed), then applied to Supabase with `alembic upgrade head`. The advisor's unindexed-foreign-key findings are cleared. Only "unused index" notes remain, expected while there is no traffic.

Local note: the 18 old pre-migration tables in the local database's `public` schema (old demo seed data) were not dropped; the agent's permission check blocked the command. They are unused. The local `db` service remains for the test suite only.

Not done: the frontend container was not started in this step (its image build stalled in `npm install` earlier). Start it with `docker compose up -d frontend`, or run `npm run dev` on Node 22.

## Awaiting owner decision

1. Provisional ADRs: P001–P005, ADR-005 (local storage), ADR-006 (transition matrix), ADR-007 (numbering, global categories, multi-department roles, manual duplicates, 7-day delay threshold, no supporting documents, comment rules). See `docs/architecture/decisions.md`.
2. AWS: S3 adapter/IAM, EC2, DNS, TLS, deployment.
3. Product gaps: supporting documents for financial requests; reopening closed issues; email notifications.
4. Repository name `dwbi-reporting-app` vs the documented product name.

## Next action

Owner review of the provisional decisions above, then approval (or not) for Playwright E2E and AWS deployment work.
