# Functional and Non-Functional Requirements

## Functional requirements

### Identity and access
- Email/password sign-in.
- Argon2 password hashing.
- JWT access token and refresh-token rotation/revocation.
- Four initial roles: Teacher/Reporter, Convenience Officer, Chairman, System Administrator.
- Support department-scoped role assignments.
- Account activation/deactivation.
- Enforce permissions and department isolation on the backend.

### Organization management
- Manage departments, buildings, floors, and rooms.
- Manage issue categories and active/inactive state.
- Support multiple departments and variable building layouts.
- Seed initial Computer Science Department, two-story building, and 12 rooms as data, not constants.

### Reporting
- Capture department, building, floor, optional room, category, title, description, priority, and photographs.
- Priorities: Low, Medium, High, Critical.
- Financial issues can omit room and capture cost/budget/justification/supporting documents.
- Teacher can view and track own submissions.

### Workflow
- Support Submitted, Under Review, Approved, Assigned, In Progress, Resolved, Closed, Rejected, Duplicate.
- Validate transitions and actor permissions.
- Require explanations for rejection and duplicate classification.
- Persist immutable status history.
- Assign issues to responsible maintenance staff.
- Support comments with `internal` or `reporter_visible` visibility.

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
- Officer: totals, new, review, unassigned, in-progress, critical, recent.
- Chairman: department statistics, category/room/priority/status charts, critical unresolved, recent, delayed.
- Admin: users, roles, departments, buildings, floors, rooms, categories.
- Issue listings support pagination, search/filter, sorting.

### Comments and notifications
- Issue comments respect visibility.
- In-app notifications for relevant submission, review, rejection, assignment, status, comment, and resolution events.
- Recipients are role- and department-aware; do not broadcast indiscriminately.
- Email notifications are deferred.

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
