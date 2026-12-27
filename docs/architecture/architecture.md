# System Architecture

## Architectural style

Use a **modular monolith** with a Next.js frontend and a FastAPI backend backed by PostgreSQL. Do not split into microservices without an explicit architecture decision and approval.

## Logical components

- Browser: Next.js UI, form validation, query/cache state, direct S3 upload using short-lived presigned URLs.
- API: FastAPI versioned REST API (`/api/v1`), authentication, authorization, validation, orchestration.
- Domain/service layer: issue lifecycle, comments, notifications, dashboards, organization configuration, image workflow.
- Persistence: PostgreSQL through SQLAlchemy 2.0 async; Alembic migrations.
- Analytics: a separate pipeline (`analytics/`) copies the data to a data warehouse; the API reads it through a second, optional, read-only connection (ADR-017, ADR-019). See [docs/analytics](../analytics/README.md).
- Object storage: private S3 bucket for image objects; database stores metadata and keys.
- Deployment: Docker/Compose locally; EC2, Nginx, HTTPS for initial deployment.

## Request flow

1. Browser sends authenticated API request.
2. FastAPI resolves identity and department-scoped permissions.
3. Endpoint validates request and delegates to service.
4. Service applies domain rules and performs transactional database work.
5. API returns a Pydantic response schema.
6. For image viewing, API authorizes issue access before generating a short-lived presigned GET URL.

## Image upload flow

1. Browser selects and previews image.
2. Browser requests upload authorization from FastAPI.
3. API authenticates user, checks issue/report context and validates metadata.
4. API generates short-lived presigned PUT URL for a server-generated object key.
5. Browser uploads directly to private S3.
6. Browser calls completion endpoint.
7. API verifies object existence, ownership, expected metadata, size/content constraints as feasible, and association.
8. API persists image metadata.
9. Issue submission completes only after required uploads are verified.

For new issue creation, define a safe draft/upload-session strategy so image objects can be authorized before the final issue row exists. Do not invent this flow during implementation; record and approve the chosen design.

## Domain modules

- Identity and access
- Organization/location configuration
- Issue reporting and lifecycle
- Image storage
- Comments and discussion
- Notifications
- Dashboards/analytics
- Administration

## Backend layering

- `api/`: HTTP routing and dependency wiring; keep routers thin.
- `schemas/`: Pydantic request/response contracts.
- `models/`: SQLAlchemy ORM entities.
- `services/`: business logic and orchestration.
- `core/`: configuration, security, permissions, exceptions, logging.
- `db/`: async session and metadata/base.
- `dependencies/`: current-user, database, and authorization dependencies.

## Frontend organization

Use route groups and feature modules. Shared layout/components should serve role dashboards without duplicating common behavior. Keep API access and validation schemas centralized where practical.

## Data isolation

Every issue query and mutation must be scoped by the caller's authorized department(s) and role. Reporter access is additionally scoped to `created_by` unless a permitted management role is acting within its department. Apply the same rules to comments, images, exports, and dashboard aggregates.

## Reliability and consistency

- Use database transactions for issue creation, status history, and notification records where consistency requires it.
- Store every status change in history.
- Avoid N+1 query patterns.
- Use pagination for list endpoints.
- Make image upload completion idempotent where practical.
- Clean abandoned upload objects through a controlled lifecycle process.

## Architecture decisions requiring confirmation

- Draft issue/upload-session model for direct S3 upload before issue creation.
- Exact refresh-token storage and rotation/revocation model.
- Notification delivery transaction/outbox approach.
- Financial approval workflow and thresholds.
