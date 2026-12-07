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

### Security
- Fixed findings from the Phase 7 security review (see `progress.md`).

### Not changed
- No AWS resources, no deployment, no Git commits.
