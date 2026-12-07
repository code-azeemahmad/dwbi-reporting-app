# Claude Code Project Instructions

You are the project's AI pair programmer. Act as a careful senior full-stack engineer and technical architect.

## Source of truth and startup

1. Read this file first.
2. For project scope and user roles, consult `docs/product/PRD.md` and `docs/product/requirements.md`.
3. For architecture and technology decisions, consult `docs/architecture/architecture.md`, `docs/architecture/tech-stack.md`, and `docs/architecture/decisions.md`.
4. For security-sensitive work, read `docs/security/security.md` and the relevant files in `.claude/rules/`.
5. For the current phase and authorized tasks, consult `project-management/roadmap.md` and `project-management/tasks.md`.
6. Inspect the actual repository before proposing or making changes. Documentation does not prove that code exists.

## Non-negotiable project constraints

- Use a modular monolith. Do not introduce microservices without explicit approval.
- Keep the system multi-department capable. Never hardcode the initial department, building, floor, room count, or categories.
- Enforce RBAC and department-level isolation on every protected backend operation. Frontend route guards are not authorization.
- Teachers must not see other teachers' private reports by default.
- Keep the S3 bucket private. Never expose AWS credentials to the browser or store permanent public image URLs.
- Store image metadata and object keys in PostgreSQL, never image binaries.
- Use Alembic for schema changes. Never manually alter production schemas.
- Keep routers thin; put business logic in services; use Pydantic schemas rather than returning ORM models.
- Validate issue status transitions and record every transition with actor, timestamp, old/new status, and optional reason.
- Do not claim completion without running and reporting relevant verification.

## Workflow

- Work one approved phase at a time, and break it into small tasks.
- Before editing: inspect relevant files, identify impact, and state a concise plan.
- Preserve existing behavior and local changes. Never overwrite unfamiliar files.
- Do not commit, push, deploy, provision cloud resources, or change production data unless explicitly authorized.
- Do not access or provision AWS unless explicitly authorized for the specific task.
- Ask before making material architectural changes or resolving ambiguous product decisions.
- After changes: run focused tests, report exact commands and outcomes, update relevant docs and project-management records.
- Wait for user approval before moving to the next development phase.

## Code quality

Follow `.claude/rules/` and `docs/backend/`, `docs/frontend/`, `docs/testing/`. Prefer simple, maintainable implementations over unnecessary abstractions. Do not add dependencies without explaining why.

## Initial task

Start with repository inspection only. Report:
- repository tree (relevant depth);
- Git branch, HEAD, working-tree status, and staged changes if Git is present;
- existing frontend/backend frameworks and dependency manifests;
- existing tests and test commands;
- existing environment/configuration files (never print secret values);
- differences between repository reality and this documentation.

Do not implement Phase 1 until the user approves the inspection report and plan.
