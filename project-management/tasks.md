# Project Tasks

Status as of 2026-12-07. A task is checked only when it was implemented **and** verified (see `progress.md` for evidence).

## Documentation baseline
- [x] Read supplied project specification; generate docs and Claude Code configuration.
- [x] Inspect the repository and reconcile documentation with reality.

## Phase 1 — Project foundation
- [x] Root `.gitignore`, `.env.example`; Docker Compose stack (db, backend, frontend) with health checks.
- [x] FastAPI app factory, settings, JSON logging, async SQLAlchemy session, `/health` and `/health/ready`.
- [x] Alembic (async) with baseline revision; `alembic check` clean.
- [x] Next.js app with TanStack Query and a typed API client; backend status page.

## Phase 2 — Database and authentication
- [x] Models and migration for identity, organization and issues; role seed.
- [x] Argon2 passwords; JWT access + rotating refresh tokens in HttpOnly cookies; logout; `/auth/me`.
- [x] RBAC principal with department-scoped roles; Origin-check CSRF defence; login rate limiting (per IP+account and per account).
- [x] Idempotent seed CLI (`seed`, `seed --demo`); role-aware app shell and login page.
- [x] Session hardening (2026-12-08): full-reload sign-out with cross-tab sync, app-wide expiry handling, cross-tab refresh lock, 30-minute idle sign-out with warning, back/forward-cache reload, self-clearing auth forms, `no-store` API responses.

## Phase 3 — Department and room management
- [x] Admin CRUD for departments, buildings, floors, rooms, categories (nothing hardcoded).
- [x] Admin user management (create, roles per department, deactivate, password reset revokes sessions).

## Phase 4 — Issue reporting and image storage
- [x] Local object storage + signed URLs (ADR-005) in place of S3.
- [x] Upload staging with magic-byte validation, size/count/pending limits, cleanup command.
- [x] Issue creation (location validation, financial fields), numbering, teacher "My reports", issue detail.

## Phase 5 — Convenience Officer workflow
- [x] Transition matrix (ADR-006) with history for every change; reject/duplicate reasons.
- [x] Assignment and reassignment to maintenance staff; maintenance work queue.
- [x] Internal vs reporter-visible comments.

## Phase 6 — Chairman
- [x] Chairman approval for financial/critical issues; guard against downgrading to bypass it.
- [x] Dashboards (status, priority, category, room, 6-month trend, critical, delayed, avg resolution) with table views.

## Phase 7 — Notifications and polish
- [x] In-app notifications (bell, list, mark read/all).
- [x] Loading, empty, error and confirmation states; responsive layout; keyboard/skip link.
- [x] Security review; all HIGH/MEDIUM findings and two LOW findings fixed with regression tests.

## Phase 8 — Testing and deployment
- [x] Backend pytest suite (416 tests) and API smoke script (`backend/scripts/smoke_test.py`).
- [x] Frontend Vitest unit tests (27 tests).
- [x] Production artifacts: frontend `runner` stage (standalone), `compose.prod.yaml`, Nginx template, `.env.production.example`.
- [x] Playwright E2E suite (`scripts/e2e.sh`).
- [x] Deployment on Vercel instead of EC2 (ADR-021, 2026-12-28).
- [ ] **Needs approval:** S3 storage adapter + IAM (ADR-002 vs ADR-005).
- [x] Shared rate-limit store before running more than one backend worker/host (ADR-020).

## Phase 9 — University-wide rollout (approved 2026-12-27)
- [x] Three roles, shorter lifecycle, one chairman per department (ADR-014, ADR-015).
- [x] Seed of 15 departments, with Computer Science lecture theatres and labs.
- [x] Searchable department field on sign-up and in the user dialog.
- [x] Documentation.
- [x] Live Supabase database: backup, migration, seed, Computer Science layout, removal of the student email domain.
- [ ] **Needs owner:** real chairmen, real room lists, confirmed department codes.

## Phase 10 — In-app camera (approved 2026-12-27)
- [x] Camera screen, video uploads and playback, documentation.
- [x] Live Supabase bucket accepts MP4 and WebM.
- [ ] **Needs a person:** try it on a real Android phone and a real iPhone.

## Phase 11 — Sample data (approved 2026-12-27)
- [x] Generator, loader, removal command and CSV sources, with tests (ADR-018).
- [x] Rehearsed on a throwaway local database.
- [x] Loaded into the live database (backup taken first).
- [ ] **Before real use:** run `purge-sample`.

## Phase 12 — Lake, lakehouse and warehouse (approved 2026-12-27)
- [x] Pipeline in `analytics/`: bronze files, silver Delta tables, data vault, star schema, tested publishing (ADR-017).
- [x] Separate logins, row-level security, run records.
- [x] First runs on the live data; totals match the application's dashboards.

## Phase 13 — Analytics dashboards (approved 2026-12-27)
- [x] Semantic model, reports and routes with department isolation (ADR-019).
- [x] Analytics page for chairmen and the administrator.
- [x] Figures reconciled with the live dashboards for all 15 departments.
- [x] Deployment: hosted warehouse on Neon (ADR-022, 2026-12-28).

## Phase 14 — BI explorer and monthly report (approved 2026-12-27)
- [x] Explorer over the semantic model, with limits and refusals of misleading splits (ADR-019).
- [x] Drill-down, roll-up, slice, dice, pivot, cross-filtering, shareable address, SQL for the administrator.
- [x] Monthly report for a department and for the university.

## Phase 15 — Presentation material (approved 2026-12-27)
- [x] `docs/analytics/`: overview, architecture, bus matrix, star schema, data vault, source to target, data dictionary.
- [x] Concepts and likely questions; ten-minute demo script with six tested queries.
- [x] README and PRD describe the analytics side.
- [ ] **Needs a person:** practise the demo once with real accounts.

## Mobile friendliness (requested 2026-12-28)
- [x] Every page checked and fixed for phones, phones held sideways and tablets, with browser tests.
- [ ] **Needs a person:** try it on a real iPhone and a real Android phone.

## Known limits (requested 2026-12-28)
- [x] At most 3 files per issue; priority and category history; shared attempt limits; second-tab sign-out; waiting-upload limit (ADR-020).
- [x] Live database: backup and migration `e81f4c6a2d95` (approved by the owner).

## Phase 16 — Maintenance officer (approved 2027-01-02)
- [x] Role, assignments, workflow, comments, dashboard and history (ADR-024).
- [x] Issue page, officer's dashboard and job list.
- [x] Warehouse: time with the officer counts as waiting to start.
- [x] Code and security reviews; their findings are fixed and tested.
- [x] Live database: backup and migration `f2b7c5d81e34` (approved by the owner).
- [x] Deployment (approved by the owner).
- [ ] A real officer account (**needs the person's name and email from the owner**).

## Phase 17 — AI business intelligence (approved 2027-01-02)
- [x] LangGraph agent with Ollama and Gemini, word rules, names, periods and follow-ups (ADR-025).
- [x] "Ask about your data" on both dashboards; room type filter in the explorer.
- [x] Relay for the local stack, stand-in model for the browser tests, and 62 questions to measure models.
- [x] Code and security reviews; their findings are fixed and tested.
- [x] Live site: Gemini key in Vercel and deployment (approved by the owner).

## Phase 18 — Spoken reports (approved 2027-01-02)
- [x] Report agent: places by code, text by the model, checks, Urdu word list, own words as the fallback (ADR-026).
- [x] "Describe the problem" on the report form; microphone for the description and the questions.
- [x] 24 made-up reports to measure models; browser test with a stand-in for speech.
- [x] Code and security reviews; their findings are fixed and tested.
- [ ] Try a real microphone on a phone and a computer, in both languages (**needs the owner**).
- [x] Live site: together with Phases 16 and 17 (approved by the owner).
