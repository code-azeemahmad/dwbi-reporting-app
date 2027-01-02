# Project Progress

## Phases 16 to 18 on the live site (2027-01-02)

| Step | Result |
|---|---|
| Backup of the live database | 22 tables; restored completely in a throwaway container, where the migration was tried first |
| Migration `f2b7c5d81e34` | Applied. 6,002 issues, 79 users and 34,591 history rows before and after; `alembic check` is clean |
| Settings in Vercel | `AI_PROVIDER` and `GEMINI_API_KEY` added |
| Check with the demo accounts | Issue list and issue page work; a teacher cannot ask for figures (403) and can describe a report |

**The new code was live before its migration**, from about 06:53 to 11:17. Vercel publishes every push to `main`, while our documentation said that a push does not deploy. The request logs of those hours show no server errors. The documentation is corrected: a migration comes before the push.

The live check also found these, now fixed with tests:

- "What is the total number of classrooms?" gave the number of all rooms in a department without classrooms. It now answers "There are no classrooms."
- "Trouble" was not understood as another word for a problem.
- One "busy" answer from Google made a report fall back to the teacher's own words. The request is now tried twice.

All backend tests after these changes: 1,048 passed.

There is no maintenance officer on the live site yet, so chairmen cannot send issues to one. They can start work without one.

## Phase 18: spoken reports (2027-01-02)

Speaking was tested with a stand-in for the browser's speech recognition; a real microphone still has to be tried.

| Check | Result |
|---|---|
| All backend tests | 1,045 passed |
| All frontend unit tests, types, lint | 308 passed; clean. On an overloaded computer a few time out, so run them alone |
| Complete browser suite (`scripts/e2e.sh`) | 89 passed |
| `qwen3:0.6b`, 24 made-up reports | 20 right in place, category and priority; the 4 others had a wrong category. 2 to 8 s each on a quiet computer, over 30 s on a busy one |
| `gemini-3.5-flash-lite`, the same reports | 17 of 17 right, about 1 s each. Then the request limit of the key was reached, and the other 7 reports used the teacher's own words |

About the 24 reports: 14 were in view while the rules were written. Of the 10 new ones, 4 were right when first asked and 3 ran out of time because the computer was busy. After corrections, 7 of 10 were right.

The code review found that danger words in Roman Urdu did not count, that "Main Building" was lost in Urdu sentences, that the microphone could stay on with its button disabled, and that a second draft could undo choices. The security review found nothing critical or high, but the notice about Google was inaccurate. All of these are fixed, with tests for the behaviour.


## Phase 17: AI business intelligence (2027-01-02)

| Check | Result |
|---|---|
| Assistant tests, with a scripted model | 152 passed, including the settings tests |
| `tests/analytics`, with the new room type filter | 128 passed |
| Other backend tests | 721 passed |
| Frontend types, lint, unit tests of the parts changed | clean; all pass |
| Browser journeys: assistant and explorer (`scripts/e2e.sh`) | 9 passed |
| `qwen3:0.6b`, 62 questions | 62 right; 49 needed no model, the others took 1 to 2 s, and the first one 17 s |
| `gemini-3.5-flash-lite`, 15 of the questions | 15 right, mostly 1 to 4 s |
| `lfm3:1.7b` | Stopped: no answer from the model within 100 s, loading included |

About the 62 questions: the word rules were written and corrected with most of them in view, so the score shows that nothing is broken rather than how well unknown questions are read. Two groups were new when first asked: 14 of 20 were right, and after corrections 12 of 12.

When the computer is short of memory, loading the model takes about 50 s and a first question can time out.

The reviews found nine kinds of question that got a confident wrong answer, such as "not critical" counting the critical issues. They are now answered correctly or refused with a reason, each with a test. The security review found no way to other departments' data and nothing critical or high; its findings are fixed.

## Phase 16: maintenance officer (2027-01-02)

| Check | Result |
|---|---|
| Backend tests (local database, in parallel parts) | 721 passed outside `tests/analytics`, and 128 in it |
| Pipeline tests | 22 passed |
| Frontend types, lint, unit tests | clean; all pass |
| Browser journeys this phase touches (`scripts/e2e.sh` with a filter) | 19 passed. The full suite runs at the end of Phase 18 |

The reviews found that a former officer still received notifications, that a reopening reason reached the officer after their access ended, and that returning a job showed an "access denied" page. All are fixed, each with a test.

## Current state (2026-12-07)

- Phases 1–7: implemented and verified locally.
- Phase 8: test suites and production artifacts done; Playwright suite written (not yet executed); deployment work outstanding.
- AWS: none accessed or provisioned. Database and images are on Supabase (ADR-008); tests and E2E stay local.
- Deployment: live on Vercel since 2026-12-28 (ADR-021). Git: initial commit `2dad222` pushed to `main` on GitHub (code-azeemahmad/dwbi-reporting-app, public) on 2026-12-07.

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

Accepted at the time (LOW), all fixed since. The session one was fixed with session management (ADR-012); the others on 2026-12-28 (ADR-020):
- Pending-upload quota check was not atomic under parallel uploads.
- Two tabs refreshing at the same instant could log the user out.
- Access JWTs remained valid up to 15 minutes after logout or password change.
- The rate limiter was per process.
- Priority/category edits were not recorded in an audit trail.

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

Local note: the 18 old pre-migration tables in the local database's `public` schema (old demo seed data) were dropped after owner approval; the local database now holds only `dwbi_project`. The local `db` service remains for the test suite only.

Frontend dev server: the Alpine image build stalls in `npm ci` on this machine, so the dev frontend runs in a `node:22-slim` container (`dwbi-frontend-dev`, `npx next dev` on :3000, API on :8000 → Supabase).

`public.rls_auto_enable()` warnings: revoking `EXECUTE` from `anon`/`authenticated` was blocked by the agent's permission check (it is outside `dwbi_project`). Owner to run in the Supabase SQL editor if wanted: `revoke execute on function public.rls_auto_enable() from anon, authenticated, public;`. The function backs Supabase's `ensure_rls` event trigger; revoking it does not stop the trigger.

Production compose: `compose.prod.yaml` no longer runs PostgreSQL or keeps image volumes. The migrate and backend services require `DATABASE_URL`, `SUPABASE_URL` and `SUPABASE_SECRET_KEY`, and force `STORAGE_BACKEND=supabase`. `.env.production.example` was updated to match. Validated with `docker compose -f compose.prod.yaml --env-file <dummy> config -q`.

## Playwright E2E (2026-12-07, approved by owner)

Written: `frontend/e2e/` (10 tests covering journeys 1–8), `frontend/playwright.config.ts`, `@playwright/test` 1.65.2, `scripts/e2e.sh`, `backend/scripts/e2e_reset_db.py`. The runner uses an isolated `facility_issues_e2e` database, local storage, a production frontend build on :3001 and a throwaway password. It never touches Supabase.

Checked: `tsc --noEmit`, `eslint`, `prettier` clean. The runner started the E2E API (reset, migrate, demo seed, health ready) and served the production frontend build.

**Not executed.** The Playwright browser image (`mcr.microsoft.com/playwright:v1.65.2-noble`, ~2 GB) could not be downloaded: the registry ran at ~17–25 KB/s, and the Debian mirrors needed for a local Chromium install ran at ~3–6 KB/s. Next step: run `scripts/e2e.sh` on a better connection, then fix any selector or timing failures. Until then the suite is unverified.

## Owner decisions and new features (2026-12-08)

Accepted: ADR-P001–P005, ADR-006, ADR-007. New: ADR-009 (reopening), ADR-010 (PDF supporting documents), ADR-011 (SMTP email). All three were built test-first.

| Check | Command | Result |
|---|---|---|
| Backend | `docker compose exec -T backend pytest -q` | 563 passed (adds reopen matrix rows and API tests, 9 document tests, 12 email tests, 1 Supabase download-link test) |
| Backend lint | `ruff check app tests && ruff format --check app tests` | clean |
| Migration `5ad2f36ddd12` | upgrade, `alembic check`, downgrade/upgrade on the test DB | clean |
| Frontend | `vitest run` (62), `tsc --noEmit`, `eslint src e2e`, `prettier --check src e2e` (node:22-slim) | passed, clean |
| Compose | `docker compose config -q`; prod with dummy env | valid |

Applied to Supabase: `alembic upgrade head` ran `5ad2f36ddd12`. Verified `issue_documents` has RLS, the deny policy, no `anon`/`authenticated` access and `service_role` access. The `dwbi_project-images` bucket's allowed types now include `application/pdf` (still private, 10 MiB). A live PDF round trip through Supabase Storage returned the exact bytes with `Content-Disposition: attachment; filename="Quote 1.pdf"`, and the object was deleted afterwards.

Email is not configured: `SMTP_HOST` is empty, so nothing is sent until the owner adds SMTP settings to `.env` (see `.env.example`). No real email was sent during development; the SMTP code is tested against a fake `smtplib`.

Not covered by E2E yet: reopening, documents and email (the E2E suite has not run at all; see above).

## Authentication: sign-up, password reset, sessions (2026-12-08)

Owner decisions: email domains per department, teacher picks the department, account active on verification; forgot password, change password, active sessions page, idle timeout. Recorded as ADR-012. Built test-first.

| Check | Command | Result |
|---|---|---|
| Backend | `docker compose exec -T backend pytest -q` | 602 passed (+18 sign-up, +20 account/session, +2 department domains) |
| Backend lint | `ruff check .` | clean |
| Migration `40818e95599b` | downgrade/upgrade on a scratch local DB; applied to Supabase | clean; new tables have RLS, the deny policy, no `anon`/`authenticated` access |
| Frontend | `vitest run` (84), `tsc --noEmit`, `eslint src`, `prettier --check src` (node:22-slim) | passed, clean |
| Live smoke (dev stack on Supabase) | login on two devices, sessions list, sign out others, new pages | other device refused immediately (401); `/signup`, `/forgot-password`, `/account` render |

Not yet verified end to end: the sign-up and reset emails themselves (SMTP is not configured; no department on Supabase has sign-up domains yet). Not covered by the E2E suite.

## Browser E2E first run (2026-12-08)

The Playwright image downloaded, so the suite ran for the first time. New `e2e/approval-flow.spec.ts` drives a critical issue through the app's own navigation: teacher reports it → officer opens it from All issues and starts the review (no Approve button for a critical issue) → chairman opens it from Notifications and approves → officer assigns → teacher sees the notifications and the Assigned status; history checked via the API.

First full runs exposed test problems, not app defects:
- `chairman-admin` "adds a building": the department button regex also matched the row's "Actions for …" menu button. Anchored it.
- Intermittent: links found on the hidden previous page (Next `cacheComponents` keeps it mounted) and typing before hydration. Navigation now waits for the destination page's heading; the comment test waits for the issue title.
- Slow first sign-in on the memory-constrained machine (3 GB). `scripts/e2e.sh` now warms up sign-in and the first pages; `signIn` waits up to 30 s.

Result: 11/11 on three consecutive cold runs and 22/22 with `--repeat-each=2`.

UX finding, fixed 2026-12-08 at the owner's request: on a financial or critical issue under review, the officer saw Reject/Duplicate but no Approve and no reason. The issue's permissions now carry `awaiting_chairman_approval` (computed in `workflow.awaits_chairman_approval`) and the issue page shows "Needs the chairman's approval" in the workflow bar on every screen size.

## Responsive audit (2026-12-08)

New `e2e/responsive.spec.ts` loads 18 pages across all roles at 320, 375, 768, 1024, 1440 and 1920 px and fails on page-level horizontal scroll or any element outside the viewport (elements inside a scrolling container are allowed). Fixes:
- `SectionCard`: the header action wraps below the title when both do not fit (Account page overflowed at 320 px).
- Tabs: the list wraps and grows instead of spilling out of its fixed-height strip; chairman dashboard tabs are full width on phones.
- Issue filters: five columns only from 1280 px (they were truncated at 1024 px).

Result: full E2E suite 47/47; vitest 84/84, tsc, eslint and prettier clean.

## Organization data on Supabase (2026-12-08)

At the owner's request: CSE `email_domains` set to `uet.edu.pk`, `student.uet.edu.pk` (sign-up lookup verified: both domains offer Computer Science, gmail.com none); the 12 rooms renamed 101–106 → N1–N6 and 201–206 → N7–N12 in one transaction (no issues referenced them); `seed --demo` created the five demo users, each verified by API sign-in. Seed data changed to match so a fresh install gets the same values.

## Category report templates (2026-12-08)

At the owner's request the report form fills a ready-made title and description from the chosen category, so a teacher can just pick the location and add photos. Stored on `issue_categories` (`template_title`, `template_description`), editable by admins, not hardcoded in the UI. Untouched template text is swapped when the category changes; typed or edited text is never overwritten (`category-template.ts`). Verification: backend 605 passed (round-trip, validation, seed); Vitest 91 passed; E2E 48 passed including the new teacher test; migration upgrade/downgrade checked on the local test DB, then applied to Supabase via backend start-up and verified by query.

## Response time (2026-12-08)

Measured first: database round-trip to Supabase Tokyo about 0.2 s and a new connection 6 s from the development machine, with about seven round-trips per request (1.5–2.8 s). Fixes (ADR-013): one-query sign-in check, health check only after idle, most-recently-used pool order, pool warm-up at start-up, 5-minute caching of organization data and location prefetch on the report form. Measured after: about 0.6 s per warm request, dropdown options in 30–60 ms. Verification: backend 609 passed (new query-count and pool tests), Vitest 91, E2E 48. The remaining 0.6 s is three round-trips to Tokyo; awaiting the owner's choice between local Postgres for development and keeping Supabase, and the production region decision.

## Database moved to Supabase Mumbai (2026-12-08)

At the owner's request the database moved to a new Supabase project in `ap-south-1`. Steps: `DATABASE_URL` corrected to the asyncpg form with `ssl=require`; `alembic upgrade head` on the empty project (all 7 migrations); every `dwbi_project` table copied from Tokyo in one transaction (20 tables, row counts match; `roles_id_seq` reset); RLS, deny policy and grants verified on all 20 app tables (`alembic_version` matches Tokyo: no RLS, no client-role access); nothing created in `public`. Backend now runs on Mumbai: warm request about 0.44 s in-process (Tokyo 0.58 s), round-trip median 206 ms.

Storage: with the Mumbai secret key in `.env`, `init-storage` created `dwbi_project-images` with Tokyo's settings (private, 10 MB, JPEG/PNG/WebP/PDF). The Tokyo project was deleted by the owner before its one object (a JPEG on CSE-2026-00001) could be copied, so that photo is lost; its database record remains. Uploads to Mumbai verified (stored and served through a signed URL).

Fix found on the way: one missing stored file made the whole photo list of its issue fail with 503. Signing now returns no URL for a missing object (other signing errors still fail), the API returns `url: null`, and the issue page shows "Photo unavailable" / "File unavailable" with the remove action still available. Verification: backend 611 passed, Vitest 91, tsc/eslint clean; checked on the real issue page.

Follow-up (owner): `.mcp.json` now targets the Mumbai project (`pgsejvoossbvogcklhqh`); the open MCP session needs a reconnect (`/mcp`) to pick it up. Test issue CSE-2026-00001 (the one with the lost photo) deleted at the owner's request with its assignment, photo record, history and notifications (cascade) and its upload record. Response times on Mumbai (5 calls each, officer, warm): median 0.36–0.46 s for profile, categories, departments, buildings and unread count; issue list median 0.86 s; occasional slow calls up to 1.3–2.6 s from network variation.

## University-wide rollout (2026-12-27)

At the owner's request the application covers 15 departments with three roles (ADR-014, ADR-015). Code, seed, sign-up search and documentation are done. Verification: backend 411 passed, ruff and `alembic check` clean; Vitest 135 passed, eslint and tsc clean; browser suite 44 passed on a fresh database. Security and code reviews: no critical findings; the high one is the student email domain on the live database, handled in the live step below.

Live database updated the same day, after the owner resumed the paused Supabase project. The `dwbi_project` schema was backed up first (outside the repository), and the whole update was rehearsed on a local restore of that backup. Applied: migration `c3a9f1d27b60`, `seed --demo` (14 departments and 14 demo chairmen added), Computer Science layout through the admin API (CS Lecture Theatres on levels 0 and 1, CS Labs with Lab 1–4), and `student.uet.edu.pk` removed from sign-up. The unused demo officer and maintenance accounts were deleted. Checked: 15 departments, 16 buildings, 32 floors, 174 rooms, 19 users, `alembic check` clean, row-level security on every application table, sign-up lists 15 departments for staff and none for students, and the Computer Science and Civil chairmen can sign in. The one existing account with a student address was deactivated at the owner's request.

## In-app camera (2026-12-27)

"Add instant photo" takes photos and videos of up to 15 seconds inside the app (ADR-016). Verification: backend 432 passed, ruff clean; Vitest 172 passed (with a longer per-test time limit, because the machine was overloaded), eslint and tsc clean. Browser suite, with Chromium's simulated camera: 46 of 47 passed in the full run; the approval-flow test reached its 60-second limit on the busy machine and passed in 15.5 s when rerun. Code review: no critical or high findings; two medium and three low ones fixed. Live storage: the bucket now accepts MP4 and WebM and is still private; a test video was uploaded, partly streamed through its signed URL, refused through a public link, and deleted.

Not verified: a real Android phone or iPhone. Phones need the app on HTTPS, which waits for deployment.

## Sample data (2026-12-27)

Phase 11 (ADR-018). 6,000 made-up issues with 34,585 status changes from June 2025 to December 2026, loaded into the live database in 30 s after a schema backup (outside the repository) and a rehearsal on a local database. Checked live: 15 departments, no notifications created, the 60 sample teachers are inactive, and the Computer Science and Civil chairmen see 609 and 601 issues, their own only. Verification: backend 449 passed, ruff clean; after a final lint-only change the 17 sample data tests were rerun. Code review: no critical or high findings; two medium and two low ones fixed. Frontend and browser suites not run: no frontend or API change.

With this volume the chairman dashboard takes 2–4 s from the development machine (many queries to a remote database). The warehouse dashboards of Phase 13 read a local database instead.

## Data warehouse (2026-12-27)

Phase 12 (ADR-017). `docker compose --profile analytics run --rm analytics run` refreshes the lake, the lakehouse, the data vault and the star schema from the live database (read-only) in about 40 s; the first full copy took 6 minutes on a slow connection. Result: 6,000 issues, 34,585 status changes, 57,059 daily backlog rows and 5,494 work orders; 192 room versions for 174 rooms. Checked: all data tests passed; a repeat run added nothing to the vault; total, open, delayed and average days for Computer Science and Civil equal the application's chairman dashboards. Pipeline tests: 19 passed, ruff clean. Security and code review: no leaks; two high findings (corrected work orders, undone register corrections) and the medium ones fixed with tests. The backend, frontend and browser suites were not run: their code did not change.

## Analytics dashboards (2026-12-27)

Phase 13 (ADR-019). The Analytics page reads the data warehouse: a chairman sees their own department, the administrator the whole university, a teacher nothing. Reconciled with the live chairman dashboards for all 15 departments (total, open, delayed, average days, six-month trend): no differences.

Verification: backend 518 passed, then the 71 analytics tests again after the last changes; ruff and `alembic check` clean; eslint, tsc and Prettier clean. Vitest: 201 of 204 passed in the full run; three existing tests hit the 5-second limit on the busy machine and passed with a longer one. Browser suite: all 54 tests passed, but over several runs, because other work overloaded the machine; two that failed on slow page loads then passed three times out of three. The responsive test's time limit now grows with its number of pages. Printed pages and phone screens checked by eye. Security and code review: no critical or high findings; one medium and seven low ones fixed.

Not verified: a deployed setup, which needs a hosted warehouse.

## BI explorer and monthly report (2026-12-27)

Phase 14 (ADR-019). Analytics has two more tabs. Explorer answers a question chosen by measure, rows, columns and chart type, with drill-down, roll-up, slice, dice, pivot, cross-filtering and a shareable address; the administrator can also read the SQL. Monthly report compares a month with the one before, for a department or the university, and prints. On the real warehouse the explorer's totals equal the Overview page (6,000 issues, 124 open, 45 delayed), and its queries took 0.01–0.6 s.

Verification: backend 577 passed, ruff and `alembic check` clean; eslint, tsc and Prettier clean. Vitest: 12 of 240 failed in a run on the overloaded machine (those inspected were 5-second timeouts); all 240 passed when rerun with `--testTimeout=30000`. Browser suite: all 59 passed in one run; after the last layout changes the analytics and explorer tests passed twice each (26 of 26) and the responsive tests were rerun. One earlier rerun had a failure while the first page was still loading after 10 seconds; it did not recur. Printed report and phone screens checked by eye. Review: no critical or high findings; four medium and four of five low ones fixed. Left as is: selecting a month on the line chart needs a pointer; the Bars view and the period filter do the same from the keyboard.

Not verified: a deployed setup, which needs a hosted warehouse.

## Presentation material (2026-12-27)

Phase 15. `docs/analytics/` explains the warehouse for the instructor and holds a ten-minute demo script. No application or pipeline code changed.

Verification: the demo's data flow (refresh, report an issue, change it, refresh again) was run on a throwaway local copy with 6,000 sample issues, never on the live database: the lakehouse got a new version and the vault kept both versions of the issue. The six demo queries run on the real warehouse. The data dictionary lists all 139 columns of the star schema. The month-end backlog from the application's structure equals the star schema's for all 18 months. Links and diagrams checked.

Final check of the whole project on the finished code: backend 577 passed; pipeline 19 passed; Vitest 240 passed; browser tests 60 passed; ruff, `alembic check`, eslint, tsc and Prettier clean. The browser and unit tests passed over several runs, not in one: other work overloaded the machine for hours, and runs during that time failed on time limits (10 to 120 s). The affected tests all passed when the machine was quiet.

Not verified: the spoken timing, and signing in as the demo accounts on the live system. One practice run by the owner is needed.

## Mobile friendliness (2026-12-28)

Requested by the owner. Every page was looked at on an emulated 360 px touch phone, the same phone held sideways and a tablet, then fixed: finger-sized controls, 16 px field text, one swiping row of analytics tabs, shadows where tables continue, low button bars and room for the home indicator. Mouse users keep the compact layout. No backend change.

Verification: Vitest 247 passed; eslint, tsc and Prettier clean. Browser suite: 71 of 73 passed in two halves; one missed a 10-second limit and one page load was aborted on the busy machine, and both passed when rerun. After a last small change to the heatmap, the 13 touch tests were run again: 12 passed, and the 13th passed once the test itself was corrected.

Not verified: a real iPhone or Android phone.

## Known limits and three files per issue (2026-12-28)

Requested by the owner (ADR-020). An issue holds at most 3 files, all kinds together. Priority and category changes appear in the history. Attempt limits are shared through the database. Two tabs no longer sign the user out, and parallel uploads cannot pass the waiting limit. The old note about sessions staying valid for 15 minutes was already out of date.

Verification: backend 592 passed; ruff and `alembic check` clean; the migration was applied, undone and applied again on a local database. Vitest 254 passed; eslint, tsc and Prettier clean. Browser suite: 74 of 75 passed; the chairman workflow ran out of its 60 seconds on the busy machine, then passed three times out of three. Review: no critical or high findings; the medium one (chosen photos lost when another file took the last place) and the low ones about this change were fixed or documented. Left as is: failed sign-ins with many different emails from one address have no limit of their own, as before.

Live database: with the owner's approval, backed up (row counts of all 20 tables compared), then migrated to `e81f4c6a2d95`. Existing rows unchanged.

## Vercel deployment (2026-12-28)

Requested by the owner (ADR-021). Live on Vercel.

Verification: backend 597 passed; ruff clean. Vitest: 260 of 261 passed in the full run; one test hit its 5-second limit on the busy machine and passed when rerun. eslint, tsc and Prettier clean. On the live site: sign-in as teacher and administrator, issue pages, photo upload with preview and removal, the 4 MB limit, refusal of a foreign origin, and the recorded client address.

The first deployment included `.env` in its private source upload, because the CLI does not apply `.gitignore`. It was not served publicly. The deployment was deleted and `.vercelignore` now lists what may be uploaded.

Not verified: email sent from the live site, and the camera on a real phone. The local browser suite was not run.

## Analytics on the live site (2026-12-29)

Approved by the owner (ADR-022). A second warehouse on Neon's free plan, filled by the `analytics-hosted` service.

Verification: 22 pipeline tests passed; ruff clean. Hosted run: 6,000 issues, 200 data tests passed. The website's login cannot write or read `raw` and `vault`, and sees no rows without a scope; connections without encryption are refused. On the live site: every analytics report answers for the administrator; the chairman gets their own department and is refused the other 14; the teacher is refused. After about seven idle minutes the first report took 3.2 s.

## Nightly refresh of the live warehouse (2026-12-29)

Requested by the owner (ADR-023), who also decided to keep the sample data.

Verification: the workflow was started by hand and succeeded in 3 min 12 s with 200 data tests passed. Compared with the run from the development machine: same issues and work orders, no false new versions in the vault, and one more day in the daily backlog. No password, key, host or user name appears in the public log.

Not verified yet: the first run started by the schedule itself.

## New site address (2026-12-30)

Requested by the owner. The site is now at https://facultyissues.vercel.app; the old address redirects to it permanently (308). `CORS_ORIGINS`, `APP_PUBLIC_URL` and `NEXT_PUBLIC_API_BASE_URL` were changed in Vercel and the live release was rebuilt with the same code.

Verification on the live site: health check ok, the login page loads and its scripts call the new address, the API accepts requests from the new origin and refuses the old one and a foreign one, and the redirect keeps the path. A read-only browser check then passed as administrator, chairman and teacher: sign-in, every analytics page the role has, filters, drill-down to rooms, and sign-out; the teacher is refused analytics (403). Users have to sign in again once, because cookies belong to an address.

## Awaiting owner decision

1. Repository name `dwbi-reporting-app` vs the documented product name.
2. Optional: revoke `EXECUTE` on `public.rls_auto_enable()` (SQL above).

## Next action

All planned phases (1 to 15) are done. Open for the owner: practise the demo, try the camera on real phones, enter the real chairmen and rooms, and configure SMTP if email is wanted.
