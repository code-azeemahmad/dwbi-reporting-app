# Functional and Non-Functional Requirements

## Functional requirements

### Identity and access
- Email/password sign-in.
- Argon2 password hashing.
- JWT access token and refresh-token rotation/revocation.
- Four roles: Teacher/Reporter, Chairman, Maintenance Officer, System Administrator (ADR-014, ADR-024).
- Maintenance officers and administrators belong to no department.
- Teachers and chairmen belong to one department; a department has at most one chairman.
- Sign-up accepts staff emails only and offers a searchable department list.
- Account activation/deactivation.
- Enforce permissions and department isolation on the backend.

### Organization management
- Manage departments, buildings, floors, and rooms.
- Manage issue categories and active/inactive state.
- Support multiple departments and variable building layouts.
- Seed the 15 departments with their buildings, floors and rooms as data, not constants.

### Reporting
- Capture department, building, floor, optional room, category, title, description, priority, and photographs or short videos.
- Priorities: Low, Medium, High, Critical.
- Financial issues can omit room and capture cost/budget/justification/supporting documents.
- Teacher can view and track own submissions.

### Workflow
- Support Submitted, Under Review, Approved, With maintenance, In Progress, Resolved, Closed, Rejected, Duplicate.
- Validate transitions and actor permissions.
- Require explanations for rejection and duplicate classification.
- Persist immutable status history.
- The chairman sends an approved issue to a maintenance officer, or starts the work without one and may name who does the repair.
- The officer allocates a number of workers to start, reports progress to the chairman, and marks the issue resolved or returns it with a reason (ADR-024).
- Support comments with `internal` (chairman, administrator), `maintenance` (also the officer) or `reporter_visible` visibility.

### Spoken reports (ADR-026)
- A teacher or chairman can say or type a report in one go, in English or Urdu. The form fills itself in, and the person checks and submits it.
- Unclear or contradictory places are shown as a choice. Typed or chosen values are never overwritten.
- The description and the question box of the dashboards can also be spoken.
- Works without a language model, with the person's own words.

### In-app camera (ADR-016)
- “Add instant photo” sits next to the unchanged photo upload.
- Tap takes a photo; hold records a video with sound, 15 seconds at most. A Photo/Video switch works without holding.
- Captures upload immediately and are never written to the phone.
- MP4 and WebM videos count towards the same limits as photos.

### Images
- Accept JPEG, PNG, WebP.
- Configurable file-size and image-count limits.
- Validate declared MIME and actual file content.
- Generate unique object keys independent of client filenames.
- Preview/remove before submission; show progress; handle failures.
- Do not accept issue submission as successful while required uploads are incomplete/failed.
- Persist metadata and S3 object key only.

### Dashboards and discovery
- Teacher: totals, pending, in-progress, resolved, recent reports, create action.
- Maintenance officer: new jobs, in progress, workers on the job, delayed, open jobs.
- Chairman, issue queue: totals, new, review, approved, with maintenance, in-progress, critical, delayed, recent.
- Chairman, analytics: department statistics, category/room/priority/status charts, critical unresolved, recent, delayed.
- Admin: departments without a chairman, users, roles, departments, buildings, floors, rooms, categories.
- Analytics page (chairman: own department; administrator: whole university): overview, classrooms, problems, performance, costs, and for the administrator departments and pipeline status. Filters, table view, CSV download and print layout (ADR-019). An explorer answers the reader's own questions (drill-down, roll-up, slice, dice, pivot), and a monthly report can be printed.
- Chairman and administrator can ask questions in everyday English or Urdu. The answer gives the figure, a chart where one helps, and how the question was understood (ADR-025).
- Issue listings support pagination, search/filter, sorting.

### Comments and notifications
- Issue comments respect visibility.
- In-app notifications for relevant submission, review, rejection, status, comment, and resolution events.
- Recipients are role- and department-aware; do not broadcast indiscriminately.
- Optional email for key events (ADR-011).

## Non-functional requirements

- Security: backend RBAC, department isolation, private S3, least privilege, secure credentials.
- Maintainability: modular monolith, thin routers, service-layer business logic.
- Reliability: transactional multi-record workflows and auditable state changes.
- Performance: pagination, indexes, avoid N+1 queries.
- Usability: responsive, accessible interfaces with loading/empty/error/success states.
- Portability: Docker-based local development.
- Deployability: EC2 + Nginx + HTTPS initial target.
- Data integrity: Alembic-managed schema changes and relational constraints.
- Observability: structured application logging without secrets or sensitive token/image URL leakage.

## Acceptance invariants

1. A teacher cannot read another teacher's private report by guessing an ID.
2. A user cannot access a department outside their authorized scope.
3. A frontend-only role restriction never substitutes for backend authorization.
4. A private image cannot be fetched without an authorized issue-level check.
5. An issue cannot be marked submitted while required image uploads are unverified.
6. Every status transition has an auditable history record.
7. Rejected and duplicate issues have a mandatory reason.
8. No room is required for a department-wide financial issue.
9. Organization structure and issue categories are configurable.
10. A maintenance officer cannot read an issue that is not assigned to them.
11. The assistant never shows a figure that did not come from a query, nor data its user could not open otherwise.
12. The assistant never submits a report.
