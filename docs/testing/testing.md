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
- One chairman per department and one department per user.
- Reports reach only the reporter's own chairman, checked across all 15 seeded departments (`test_reporting_isolation.py`).
- The three-roles migration on a database with old roles and assigned issues.
- Comment visibility.
- Notification recipient rules.
- Dashboard aggregation and filters.
- Analytics: allowed and denied on every route, row-level security, figures from a small made-up warehouse. `tests/warehouse_schema.sql` copies the structure of the real one; update it when `analytics/dbt/models/mart` changes.

- Assistant: the word rules, retry and give-up, refusals, follow-ups and limits, with a scripted model (`tests/assistant`). No test calls a real model.
- Spoken reports: places and contradictions, invented numbers and places, Urdu, danger words, no model or a slow one, and who may use them (`tests/test_report_draft.py`).

### Measuring the language models

`backend/scripts/assistant_eval.py` asks a model 62 questions whose correct reading is known. It needs no database. Run it after changing the rules, the instructions or the model; the command is at the top of the file.

`backend/scripts/report_eval.py` does the same for 24 made-up spoken reports. It compares place, category and priority, and prints the text to be read.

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
4. Chairman takes an issue from review to closed, or rejects it with a reason.
5. Reporter sees shared comments but not the chairman's private notes.
   - The chairman sends an issue to the maintenance officer, who allocates workers, reports progress and resolves it, or returns it.
6. Chairman views department analytics and filters.
7. Admin manages organization structure and categories.
8. Chairman and administrator use the Analytics page: tabs, filters, CSV, print, and no access for teachers.
9. Explorer: drill down and roll up, pivot, cross-filter, SQL for the administrator only; monthly report.
   - Chairman and administrator ask a question and open the answer in the explorer. The model is a stand-in (`backend/scripts/e2e_ollama.py`).
8. Cross-department access attempts are denied.
9. Teacher takes a photo and a video with the in-app camera; the chairman plays the video.
10. A new teacher finds their department by searching; a student email is offered none.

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

`responsive.spec.ts` checks that every page fits at 320 to 1920 px. `mobile.spec.ts` emulates a touch phone, the same
phone held sideways and a tablet, and checks field text (16 px), control height (40 px), the report form's button bar,
the analytics tabs, the organization page and dialogs. It uses Chromium; it does not replace a try on a real iPhone.

## Test discipline

- Use isolated test databases and fake/local object storage where possible.
- Never use production data or credentials.
- Test both allowed and denied cases.
- Report exact commands, results, skipped tests, and blockers.
- Do not treat skipped or unexecuted tests as passing.

## Implemented suites and commands

| Suite | Location | Command |
|---|---|---|
| Backend unit + integration (432 tests, real PostgreSQL `*_test` DB, temp-dir object storage) | `backend/tests/` | `docker compose exec backend pytest -q` |
| Status transition matrix (every role × status × target) | `backend/tests/test_workflow_matrix.py` | included above |
| Security regressions | `backend/tests/test_security_regressions.py` | included above |
| API journey smoke test (demo seed required) | `backend/scripts/smoke_test.py` | `docker compose exec -T backend python scripts/smoke_test.py` |
| Frontend unit/component (Vitest + Testing Library, jsdom) | `frontend/src/**/*.test.ts(x)` | `npm test` (Node ≥ 20.19; 22 recommended) |
| Browser E2E (Playwright, Chromium; journeys 1–10) | `frontend/e2e/` | `scripts/e2e.sh` (or `npm run e2e` in `frontend/`). 47 tests, including the in-app camera with Chromium's simulated camera (`camera.spec.ts`), the session journeys (`session.spec.ts`: empty sign-in form after sign-out, Back after sign-out, signed-in user on /login, sign-out across tabs, idle warning and sign-out with a fake clock), the teacher → chairman handoff (`approval-flow.spec.ts`), the department search (`signup.spec.ts`) and the responsive audit (`responsive.spec.ts`: every role's pages at 320, 375, 768, 1024, 1440 and 1920 px fail on horizontal page scroll or any element outside the viewport, and save full-page screenshots). First executed 2026-12-08: green on three consecutive cold runs and with `--repeat-each=2`. |
