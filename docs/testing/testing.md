# Testing Strategy

## Backend (pytest)

Required coverage:
- Authentication and refresh/logout behavior.
- Role and department authorization.
- Cross-department isolation.
- Teacher ownership/private report visibility.
- Issue creation and validation.
- Image presign, completion, ownership, and access checks.
- Status transition matrix and mandatory rejection/duplicate reasons.
- Assignment behavior and history.
- Comment visibility.
- Notification recipient rules.
- Dashboard aggregation and filters.

## Frontend

Test:
- Form validation.
- Authentication flow.
- Role-based navigation presentation.
- Dependent location selectors.
- Image preview, removal, progress, failure, and retry.
- Issue filtering and details.
- Error/empty/loading/success states.

## End-to-end (Playwright)

Critical journeys:
1. Teacher signs in and submits an issue with multiple images.
2. Teacher sees own report and status updates.
3. Teacher cannot access another teacher's private report.
4. Officer reviews, approves/rejects, assigns, and updates an issue.
5. Reporter sees reporter-visible comments but not internal comments.
6. Chairman views department analytics and filters.
7. Admin manages organization structure and categories.
8. Cross-department access attempts are denied.

### Running the browser E2E suite

`scripts/e2e.sh [playwright args]` needs only Docker. It:

- starts the compose `db` service and an API container on `localhost:8001` whose database is
  `facility_issues_e2e` (dropped, migrated and demo-seeded on every run; the reset helper
  refuses any database that is not local or not named `*_e2e`), with local file storage;
- builds the frontend in production mode and serves it on `localhost:3001`;
- runs Playwright from the official `mcr.microsoft.com/playwright` image (keep its tag equal
  to the `@playwright/test` version) with a throwaway password generated for the run.

It never uses Supabase or the dev/test databases, and the dev stack on :3000/:8000 keeps
running. Failure traces and screenshots go to `frontend/test-results/`, the HTML report to
`frontend/playwright-report/` (both git-ignored). Example: `scripts/e2e.sh -g "Teacher"`.

## Test discipline

- Use isolated test databases and fake/local object storage where possible.
- Never use production data or credentials.
- Test both allowed and denied cases.
- Report exact commands, results, skipped tests, and blockers.
- Do not treat skipped or unexecuted tests as passing.

## Implemented suites and commands

| Suite | Location | Command |
|---|---|---|
| Backend unit + integration (616 tests, real PostgreSQL `*_test` DB, temp-dir object storage) | `backend/tests/` | `docker compose exec backend pytest -q` |
| Status transition matrix (every role × status × target) | `backend/tests/test_workflow_matrix.py` | included above |
| Security regressions | `backend/tests/test_security_regressions.py` | included above |
| API journey smoke test (demo seed required) | `backend/scripts/smoke_test.py` | `docker compose exec -T backend python scripts/smoke_test.py` |
| Frontend unit/component (Vitest + Testing Library, jsdom) | `frontend/src/**/*.test.ts(x)` | `npm test` (Node ≥ 20.19; 22 recommended) |
| Browser E2E (Playwright, Chromium; journeys 1–8) | `frontend/e2e/` | `scripts/e2e.sh` (or `npm run e2e` in `frontend/`). 52 tests, including the session journeys (`session.spec.ts`: empty sign-in form after sign-out, Back after sign-out, signed-in user on /login, sign-out across tabs, idle warning and sign-out with a fake clock), the teacher → officer → chairman handoff (`approval-flow.spec.ts`) and the responsive audit (`responsive.spec.ts`: every role's pages at 320, 375, 768, 1024, 1440 and 1920 px fail on horizontal page scroll or any element outside the viewport, and save full-page screenshots). First executed 2026-12-08: green on three consecutive cold runs and with `--repeat-each=2`. |
