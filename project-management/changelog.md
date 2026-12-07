# Changelog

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

### Fixed
- Dashboard trend chart omitted the current month.

### Security
- Fixed findings from the Phase 7 security review (see `progress.md`).

### Not changed
- No AWS resources, no deployment, no Git commits.
