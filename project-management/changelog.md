# Changelog

## Spoken reports (2027-01-02)

### Added
- "Describe the problem" on the report form: say or type everything at once, in English or Urdu, and the form fills itself in for checking (ADR-026).
- A microphone for the description and for the questions on the dashboards.
- A limit on uses of the language model by everybody together.

### Fixed
- A comment typed while the previous one was still being sent was lost.
- The example questions made the dashboards scroll sideways on narrow phones.

## Questions in everyday language (2027-01-02)

### Added
- "Ask about your data" on the chairman's and the administrator's dashboards, in English and Urdu, with a local Ollama model or Gemini (ADR-025). Off until `AI_PROVIDER` is set.
- Explorer: a filter on the kind of room.

## Maintenance officer (2027-01-02)

### Added
- Role `maintenance_officer`: a central office that receives approved issues from chairmen, allocates workers, reports progress and finishes the repair (ADR-024).
- "Send to maintenance", the Maintenance card, the officer's dashboard and job list, and comments between the chairman and the officer.

### Changed
- `assigned` is a status again, shown as "With maintenance". Starting work without an officer is now "Start without maintenance".
- Time with the officer before work starts counts as "waiting to start" in the analytics.

## Unreleased (2026-12-07)

### Added
- Phase 1: Docker Compose stack, FastAPI and Next.js skeletons, Alembic, health checks.
- Phase 2: identity and organization schema, cookie-based JWT auth with rotating refresh tokens, RBAC with department scope, CSRF origin check, login rate limiting, seed CLI.
- Phase 3: admin management of departments, buildings, floors, rooms, categories, users.
- Phase 4: local object storage with signed URLs, staged image uploads, issue reporting and numbering.
- Phase 5: status workflow with full history, assignments, internal/reporter-visible comments.
- Phase 6: chairman approval rule and role dashboards with accessible charts and table views.
- Phase 7: in-app notifications; UI states and responsive/accessibility polish.
- Phase 8 (partial): backend and frontend test suites, API smoke script, production frontend image, `compose.prod.yaml`, Nginx template.

### Changed (UI/UX redesign)
- Design tokens: status tones, type scale, sidebar accent, motion. Shared `SectionCard`, `StatCard`, `DescriptionList` and `WorkflowPipeline` components.
- Role dashboards: workflow pipeline, actionable stat cards, charts using the app's wording and month labels.
- Issues: labelled filters, removable filter chips with Clear all, mobile filter sheet, issue table that fits tablet widths.
- Issue detail: labelled priority control, workflow actions sticky on mobile, staff-only comment visibility as a segmented control.
- Report form: numbered sections and a sticky mobile submit. Login: split layout, show/hide password, Caps Lock hint.
- Admin: organization browser, categories and users share one row-actions menu with confirmation. Users render as cards on phones.
- App shell: grouped sidebar with user block, page title in the mobile header, sidebar from 1024 px.

### Added (owner decisions 2026-12-08)
- Reopening (ADR-009): the reporter, officer or chairman can send a resolved or closed issue back to review with a required reason; it is re-approved and reassigned from scratch. The button reads "Reopen".
- Supporting documents (ADR-010): PDFs on financial requests (10 MB, 5 per issue), downloaded through short-lived attachment links. Migration `5ad2f36ddd12` adds `issue_documents` with RLS; the Supabase bucket now also accepts `application/pdf`.
- Email (ADR-011): optional SMTP email for status changes (reporter), assignments (staff) and approval requests (chairman), sent only after commit. Off unless `SMTP_HOST` is set.

### Added (authentication, 2026-12-08)
- Teacher self sign-up with a university email verified by an emailed 6-digit code (ADR-012). Departments list accepted email domains (Admin → Organization); the teacher picks their department; the account is created and signed in on verification.
- Forgot password by emailed code; change password from the new Account page.
- Session management: Account page lists signed-in devices with sign-out per device or for all others; sign-out takes effect immediately; sessions end after 72 h idle and 7 days absolute.
- Migration `40818e95599b` (`pending_signups`, `password_reset_codes`, department email domains, session details), applied to Supabase.

### Changed (session management, 2026-12-08)
- Sign-out does a full page load of `/login`. The sign-in boxes are always empty afterwards, and the previous user's pages and data no longer survive in memory. Other open tabs sign out too, and Back does not show a signed-in page.
- Signing out the current session from Account also does a full sign-out.
- An expired or revoked session signs out once, app-wide. The user sees a notice and returns to the same page after signing in. Previously this caused double redirects and bursts of 401s.
- Tabs take turns refreshing the session, so two tabs refreshing together no longer sign each other out through reuse detection.
- 30-minute inactivity sign-out with a one-minute warning (`NEXT_PUBLIC_IDLE_TIMEOUT_MINUTES`).
- Signed-in users opening /login, /signup or /forgot-password go to the app. Auth forms clear themselves when their page is hidden and use unique field ids.
- Backend: logout also ends the session named by the access token. API responses are `Cache-Control: no-store`. Successful password changes no longer count towards the change-password rate limit.

### Changed (decisions)
- ADR-P001–P005, ADR-006 and ADR-007 accepted by the owner.

### Added (E2E)
- Playwright browser E2E suite for journeys 1–8 (`frontend/e2e/`) and `scripts/e2e.sh`, which runs it against an isolated local stack. Not yet executed.

### Changed (Supabase, ADR-008)
- Database moved to a shared Supabase project: every object lives in the `dwbi_project` schema, including the Alembic version table.
- New migration `5b1d0c7e2a91` enables RLS with a restrictive deny-all policy on every table. Client roles get no grants; `service_role` gets full access.
- Images can be stored in the private Supabase Storage bucket `dwbi_project-images` (`STORAGE_BACKEND=supabase`), served through batched, short-lived signed URLs. New `python -m app.cli init-storage` creates the bucket.
- Storage failures return HTTP 503 `storage_unavailable` instead of a generic 500.
- `httpx` became a runtime dependency (Storage REST client).
- `compose.prod.yaml` targets Supabase: no local PostgreSQL or volumes; Supabase settings are required.
- Migration `664c6c2e3268`: indexes on 11 previously unindexed foreign keys (Supabase performance advisor).
- Database connect timeout default raised from 5 s to 20 s for the remote pooler.
- Database outages return HTTP 503 `database_unavailable` instead of 500.
- Supabase uploads set `Cache-Control` to the signed-URL lifetime, so CDN copies of deleted images expire with their URL.

### Fixed
- Dashboard trend chart omitted the current month.

### Security
- Fixed findings from the Phase 7 security review (see `progress.md`).

### Not changed
- No AWS resources, no deployment, no Git commits.

### Added / fixed (2026-12-08, responsive)
- Playwright E2E: teacher → officer → chairman approval flow and a responsive audit of every role's pages from 320 to 1920 px.
- Section card headers wrap their action on narrow phones; tab lists wrap instead of overflowing; issue filters use five columns only from 1280 px.
- Officers see "Needs the chairman's approval" on a financial or critical issue under review (new `awaiting_chairman_approval` permission flag).

### Added (2026-12-08, report form)
- Ready-made report text per category: picking a category fills the title and description; the reporter can overwrite them, and their edits are kept when switching category. Admins edit or clear the texts in Admin → Categories. Migration `bc4dde78a96d` adds two nullable columns and fills texts for the seeded categories ("Other" has none); applied to Supabase.

### Performance (2026-12-08)
- Requests about 3× faster against the remote Supabase database (ADR-013): the sign-in check is one query instead of three, connections are health-checked only after 30 s idle, the pool is warmed at start-up and reuses the most recent connection, and the report form preloads floors and rooms so the dropdowns respond immediately.

### Changed (2026-12-08, infrastructure)
- Database and storage moved to a new Supabase project in `ap-south-1` (Mumbai); the Tokyo project was deleted. All database rows were copied and verified; one stored photo could not be copied before the deletion.

### Fixed (2026-12-08)
- A photo or document whose stored file is missing no longer breaks the issue's whole photo or document list; it is shown as unavailable and can be removed.
- The backend no longer hangs at start-up (or on a request) when the network path to the database drops: queries without a reply fail after 30 s (600 s for migrations).

### Fixed (2026-12-24)
- The local frontend no longer recompiles and re-renders `/` and `/dashboard` every 10 seconds: the Compose health check now requests a static file (`/health.txt`) instead of a page.
- Rooms are listed in number order (N7, N8 … N12) instead of text order (N10, N11, N12, N7 …).

### Changed (2026-12-27, university-wide)
- **Breaking:** three roles only: administrator, teacher and chairman (ADR-014). The convenience officer and maintenance roles, assignment and the "Assigned" status are removed; the chairman handles every issue of the department. Migration `c3a9f1d27b60`.
- One chairman per department, and one department per user (ADR-015).
- Internal comments are now private notes for the chairman and administrators.
- New seed: 15 departments with buildings, floors and rooms (placeholders outside Computer Science) and a demo chairman for each. Sign-up accepts staff emails only (`uet.edu.pk`).

### Added (2026-12-27)
- Searchable department field on the sign-up page and in the admin user dialog.
- The admin dashboard counts departments without a chairman.
- The chairman is alerted when an existing report becomes financial or critical.

### Fixed (2026-12-27)
- Changing a user's email to one already in use while changing their roles answers 409 instead of 500.
- Changing the email on the sign-up form clears a department that the new email cannot join.

### Added (2026-12-27, in-app camera)
- "Add instant photo": tap for a photo, hold for a video of up to 15 seconds. Captures upload at once and are not saved on the phone (ADR-016). Uploads accept MP4 and WebM, and the issue page plays videos.
- `init-storage` also updates the allowed file types of an existing bucket.
- The browser warns before a reload or closed tab loses attached files that were not submitted yet; previews survive leaving the form and coming back.

### Added (sample data, 2026-12-27)
- `seed-sample`, `export-sample-sources` and `purge-sample` commands: 18 months of made-up issues, a room register and repair work orders for the analytics demo (ADR-018).

### Added (data warehouse, 2026-12-27)
- `analytics/`: a pipeline from the application, a room register and repair work orders to a data lake, Delta lakehouse, data vault and star schema, with data tests, run records and row-level security (ADR-017).
- `DELAY_THRESHOLD_DAYS` in `.env` now reaches the backend and the pipeline, so both use the same limit.

### Added (analytics dashboards, 2026-12-27)
- Analytics page: department reports for each chairman, university reports for the administrator, from the data warehouse (ADR-019). Filters, table view for each chart, CSV download, print layout and pipeline status.
- `/api/v1/analytics` routes and the optional `WAREHOUSE_DATABASE_URL`.

### Added (BI explorer and monthly report, 2026-12-27)
- Explorer tab: one measure by one or two dimensions, as bars, line, heatmap or pivot table. Drill down, roll up, pivot, cross-filtering, shareable address, CSV, and the SQL for administrators.
- Monthly report tab: figures with the change from the month before, a written summary and charts, ready to print.

### Added (presentation material, 2026-12-27)
- `docs/analytics/`: overview, architecture, bus matrix, star schema, data vault, source to target, data dictionary, concepts with likely questions, a ten-minute demo script and six demo queries. README and PRD cover the analytics side.

### Changed (phones and tablets, 2026-12-28)
- Finger-sized controls on every touch screen, including tablets and phones held sideways; mouse users keep the compact ones. Fields no longer make iPhones zoom in.
- Analytics tabs stay in one row that swipes; wide tables and heatmaps show a shadow where there is more.
- The report form's buttons share one low bar, dialogs have a larger close button, and roles in the user dialog have room for the department name.
- Organization: picking a department, building or floor scrolls to what is inside it.

### Fixed (2026-12-28)
- Analytics called a department without data "Whole university"; the figures were right, the name was not.

### Fixed (2026-12-27)
- Analytics filters: two quick changes in a row no longer lose the first one.

### Changed (limits, 2026-12-28, ADR-020)
- An issue holds at most 3 files: photos, videos and PDF documents together (before: 10 photos and videos, and 5 PDFs). Issues with more keep them.
- An issue's history also shows who changed the priority or category, and from what to what.
- Limits on sign-in attempts, codes and password changes are shared by all backend processes and survive a restart. Migration `e81f4c6a2d95` adds `issue_changes` and `rate_limit_hits`.

### Fixed (limits, 2026-12-28)
- Two tabs renewing the session at the same moment no longer sign the user out.
- Uploading many files at once can no longer pass the limit of 20 waiting uploads.
