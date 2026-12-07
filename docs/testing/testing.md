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

## Test discipline

- Use isolated test databases and fake/local object storage where possible.
- Never use production data or credentials.
- Test both allowed and denied cases.
- Report exact commands, results, skipped tests, and blockers.
- Do not treat skipped or unexecuted tests as passing.

## Implemented suites and commands

| Suite | Location | Command |
|---|---|---|
| Backend unit + integration (416 tests, real PostgreSQL `*_test` DB, temp-dir object storage) | `backend/tests/` | `docker compose exec backend pytest -q` |
| Status transition matrix (every role × status × target) | `backend/tests/test_workflow_matrix.py` | included above |
| Security regressions | `backend/tests/test_security_regressions.py` | included above |
| API journey smoke test (demo seed required) | `backend/scripts/smoke_test.py` | `docker compose exec -T backend python scripts/smoke_test.py` |
| Frontend unit/component (Vitest + Testing Library, jsdom) | `frontend/src/**/*.test.ts(x)` | `npm test` (Node ≥ 20.19; 22 recommended) |
| Browser E2E (Playwright) | — | **Not yet implemented.** Journeys 1–8 above are covered at the API level by pytest and the smoke script, not in a browser. |
