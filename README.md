# University Facility & Classroom Issue Management System

A web application for reporting, reviewing and resolving facility problems across a university's departments.

Teachers report an issue with photographs. Their department's chairman reviews it, approves it and sees the repair through, and the teacher can follow it until it is closed. Every status change is recorded with who made it, when and why.

For a data warehousing and business intelligence course, the project also includes a complete analytics side: a data lake, lakehouse, data vault and star schema, and dashboards and a self-service explorer built into the application.

The seed data covers 15 departments. Departments, buildings, floors, rooms and issue categories are all configured in the application rather than in code.

![Next.js 16](https://img.shields.io/badge/Next.js-16-black)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1)

## Contents

- [Features](#features)
- [Roles](#roles)
- [Issue lifecycle](#issue-lifecycle)
- [Architecture](#architecture)
- [Data warehouse and analytics](#data-warehouse-and-analytics)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Testing](#testing)
- [Project structure](#project-structure)
- [Security](#security)
- [Deployment](#deployment)
- [Project status](#project-status)
- [Documentation](#documentation)

## Features

- **Issue reporting:** location, category, priority and up to 3 files per issue (photos, videos and PDF documents together), with ready-made report text for each category.
- **Instant photo:** a camera inside the app; tap for a photo or hold for a video of up to 15 seconds. It uploads at once and is not saved on the phone. Needs HTTPS (or `localhost`).
- **Review:** the chairman approves, rejects, marks as duplicate, starts and closes work; resolved or closed issues can be reopened.
- **Urgent issues:** the chairman is emailed about financial requests and critical issues. Financial requests can carry cost details and PDF supporting documents.
- **Discussion:** comments are either visible to the reporter or private notes for the chairman and administrators.
- **Dashboards:** role-specific views of status, priority, category, room, six-month trend, delayed issues and average resolution time. Every chart also has a table view.
- **Analytics:** department analytics for each chairman and university analytics for the administrator, read from the data warehouse: trends, room and problem heatmaps, repair costs, a self-service explorer (drill-down, pivot, cross-filtering) and a printable monthly report.
- **Notifications:** in-app for workflow events, with optional email over SMTP.
- **Accounts:** teacher sign-up with a verified staff email and a searchable department list, password reset, and a page to review and end active sessions.
- **Administration:** departments, buildings, floors, rooms, categories, users and roles.

## Roles

Teachers and chairmen belong to one department. Each department has at most one chairman.

| Role | What they can do |
|---|---|
| Teacher | Report issues and follow their own reports. Cannot see other teachers' reports. |
| Chairman | Handle every issue in their department from review to closing, see its dashboards, and report issues. |
| System administrator | Manage organisation data, categories and users. Has read-only access to issues in all departments. |

## Issue lifecycle

```mermaid
stateDiagram-v2
    state "Under review" as UnderReview
    state "In progress" as InProgress

    [*] --> Submitted
    Submitted --> UnderReview
    UnderReview --> Approved
    Approved --> InProgress
    InProgress --> Resolved
    Resolved --> Closed

    Submitted --> Rejected
    Submitted --> Duplicate
    UnderReview --> Rejected
    UnderReview --> Duplicate

    Resolved --> UnderReview: reopen
    Closed --> UnderReview: reopen
```

Rejecting, marking as duplicate and reopening require a reason. The backend checks each transition against the user's role; the full matrix is ADR-014 in the [architecture decisions](docs/architecture/decisions.md).

## Architecture

The system is a modular monolith: one Next.js frontend, one FastAPI backend and one PostgreSQL database.

```mermaid
flowchart LR
    Browser["Browser<br/>Next.js UI"] -->|"REST /api/v1<br/>HttpOnly cookies"| API["FastAPI backend"]
    API --> DB[("PostgreSQL")]
    API --> Storage[("Private object storage<br/>local or Supabase")]
    API -.->|optional| SMTP["SMTP server"]
    Browser -->|"short-lived signed URLs"| Storage
```

With local storage, the backend itself serves the signed URLs.

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, shadcn/ui-style components |
| Forms and data | React Hook Form, Zod, TanStack Query, Recharts |
| Backend | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 (async), Alembic |
| Database | PostgreSQL 17 locally, or Supabase PostgreSQL |
| File storage | Local filesystem, or a private Supabase Storage bucket |
| Data warehouse | Delta Lake, DuckDB, dbt, PostgreSQL |
| Testing | pytest, Vitest, Playwright |
| Packaging | Docker, Docker Compose, Nginx |

## Data warehouse and analytics

```mermaid
flowchart LR
    S["Application database<br/>Room register (CSV)<br/>Work orders (CSV)"] --> B["Data lake<br/>raw files"]
    B --> L["Lakehouse<br/>Delta tables"]
    L --> V["Data vault<br/>full history"]
    V --> M["Star schema<br/>4 facts, 9 dimensions"]
    M --> A["Dashboards, explorer,<br/>monthly report"]
```

One command refreshes every layer, tests the result and publishes it only when all tests pass. Chairmen see their own department and the administrator sees the university; the API and the warehouse's row-level security both enforce this.

Start with the [overview](docs/analytics/README.md). It leads to the diagrams, the bus matrix, the data dictionary, the [reasons for each concept](docs/analytics/concepts.md) and a [ten-minute demo script](docs/analytics/demo-script.md). The issues shown in the analytics are generated sample data.

To set it up after the steps below, see [analytics/README.md](analytics/README.md). The rest of the application works without it.

## Getting started

### Prerequisites

- Docker with Compose v2
- Python 3, used below only to generate a secret
- Node.js 22, only if you want to run frontend tooling outside Docker

### Run the application

1. Clone the repository and create your environment file.

   ```bash
   git clone https://github.com/code-azeemahmad/dwbi-reporting-app.git
   cd dwbi-reporting-app
   cp .env.example .env
   ```

2. Generate a signing secret and set it as `JWT_SECRET` in `.env`.

   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

3. In `.env`, also set `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` and `SEED_DEMO_PASSWORD`. Passwords must have at least 10 characters.

4. Start the stack. Database migrations run automatically.

   ```bash
   docker compose up -d --build
   ```

5. Load the initial data and demo users.

   ```bash
   docker compose exec backend python -m app.cli seed --demo
   ```

| Service | URL |
|---|---|
| Web application | http://localhost:3000 |
| API | http://localhost:8000/api/v1 |
| Interactive API docs | http://localhost:8000/docs |

### Demo accounts

All demo accounts use the password you set in `SEED_DEMO_PASSWORD`; replace them with real accounts before real use. The seed command refuses to create them in production.

| Email | Role |
|---|---|
| `teacher@example.edu`, `teacher2@example.edu` | Teacher |
| `chairman@example.edu` | Chairman of Computer Science |
| `chairman.<code>@example.edu`, e.g. `chairman.civ@example.edu` | Chairman of each other department |

To sign in as system administrator, use your `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD`.

### Common commands

```bash
docker compose logs -f backend                                # follow the API logs
docker compose exec backend alembic upgrade head              # apply migrations
docker compose exec backend python -m app.cli cleanup-uploads # delete expired, unattached uploads
docker compose exec backend python -m app.cli seed-sample           # add 6,000 made-up issues (ADR-018)
docker compose exec backend python -m app.cli export-sample-sources # write the CSV files that go with them
docker compose exec backend python -m app.cli purge-sample          # remove the made-up issues again
docker compose --profile analytics run --rm analytics run           # refresh the data warehouse (analytics/README.md)
docker compose down                                           # stop the stack and keep its data
```

`docker compose down -v` also deletes the local database and all locally stored files.

## Configuration

Settings come from environment variables. [`.env.example`](.env.example) lists the ones used for local development.

| Variable | Required | Purpose |
|---|---|---|
| `JWT_SECRET` | Yes | Signing secret, at least 32 characters |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Yes | Local database; `.env.example` provides development values |
| `DATABASE_URL` | No | Use an external database such as Supabase instead of the local one |
| `CORS_ORIGINS` | No | Browser origins allowed to call the API |
| `NEXT_PUBLIC_API_BASE_URL` | No | API address as seen by the browser |
| `WAREHOUSE_READER_PASSWORD` | No | Lets the Analytics page read the data warehouse; without it only that page is unavailable |
| `STORAGE_BACKEND` | No | `local` (default) or `supabase` |
| `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_STORAGE_BUCKET` | With `supabase` storage | Supabase Storage connection; the secret key must stay on the server |
| `SMTP_*` | No | Outgoing email; disabled while `SMTP_HOST` is empty |
| `SEED_*` | For seeding | Initial administrator and demo password |

Without SMTP, sign-up and password reset codes are written to the backend log in local development. In production those features need SMTP.

The [local development guide](docs/operations/local-development.md) covers the remaining settings and their defaults.

## Testing

Backend linting and tests, which use a separate local test database:

```bash
docker compose exec backend sh -c "ruff check . && ruff format --check . && pytest -q"
```

Frontend checks, with Node.js 22:

```bash
cd frontend
npm ci
npm run typecheck && npm run lint && npm test && npm run build
```

Browser tests, run from the repository root. They build an isolated stack on ports 3001 and 8001 and download the Playwright image (about 2 GB) on first use:

```bash
scripts/e2e.sh
```

API smoke test, which needs the demo users:

```bash
docker compose exec -T backend python scripts/smoke_test.py
```

The smoke test creates an issue in whichever database the running stack uses, so do not run it against shared or production data.

## Project structure

```text
.
├── analytics/                Data pipeline: lake, lakehouse, data vault, star schema
├── backend/
│   ├── alembic/              Database migrations
│   ├── app/
│   │   ├── analytics/        Semantic model and warehouse queries
│   │   ├── api/v1/           HTTP routes
│   │   ├── core/             Settings, security, permissions, error handling
│   │   ├── models/           SQLAlchemy models
│   │   ├── schemas/          Request and response schemas
│   │   ├── seed/             Initial and demo data
│   │   └── services/         Business logic
│   └── tests/                pytest suite
├── frontend/
│   ├── e2e/                  Playwright tests
│   └── src/
│       ├── app/              Pages and layouts
│       ├── components/       Shared UI
│       ├── features/         Feature modules
│       └── lib/              API client and utilities
├── deploy/nginx/             Reverse proxy template
├── docs/                     Product and technical documentation
├── project-management/       Roadmap, tasks, progress and changelog
├── scripts/                  End-to-end test runner
├── compose.yaml              Local development stack
└── compose.prod.yaml         Production stack
```

## Security

- The backend enforces role and department checks on protected operations. Frontend guards are only for usability.
- Passwords are hashed with Argon2. Sessions use HttpOnly cookies, short-lived access tokens and rotating refresh tokens.
- State-changing requests are checked against the allowed origins, and sign-in and email code requests are rate limited.
- Uploads are validated by file signature and size, and stored under server-generated names. Files are served only through short-lived signed URLs.
- Database tables have row-level security that denies direct access from Supabase client roles.

Never commit `.env` files or real credentials. See the [security documentation](docs/security/security.md) for details.

## Deployment

The application runs on Vercel at https://dwbi-reporting-app.vercel.app. See the [deployment guide](docs/operations/deployment.md) for releases and settings.

To run it on your own server instead:

[`compose.prod.yaml`](compose.prod.yaml) defines a production stack with Nginx and TLS in front of the frontend and backend. It uses Supabase for the database and file storage, and applies migrations before the API starts.

1. Copy [`.env.production.example`](.env.production.example) to `.env.production` and fill in the values.
2. Put `fullchain.pem` and `privkey.pem` in the directory named by `TLS_CERT_DIR`.
3. Build and start the stack.

   ```bash
   docker compose -f compose.prod.yaml --env-file .env.production up -d --build
   ```

4. On a new Supabase project, create the private storage bucket.

   ```bash
   docker compose -f compose.prod.yaml --env-file .env.production exec backend python -m app.cli init-storage
   ```

`BACKEND_WORKERS` may be raised; rate limits are shared through the database, and each worker opens its own database connections. Host the backend in the same region as the database to keep response times low.

## Project status

The features described above are implemented and covered by automated tests. It is deployed on Vercel, without the analytics pages, which need a hosted warehouse.

Outstanding work:

- Replace the placeholder rooms and demo chairmen with the real ones.
- Choose and provision hosting, DNS and TLS certificates.
- Provide a hosted warehouse; until then the Analytics page works only where the pipeline runs.
- Remove the sample issues (`purge-sample`) before real use.
- Configure an SMTP service for email.

The [progress log](project-management/progress.md) and [changelog](project-management/changelog.md) have the history.

## Documentation

| Topic | Location |
|---|---|
| Product requirements | [PRD](docs/product/PRD.md), [functional requirements](docs/product/requirements.md) |
| Architecture | [Overview](docs/architecture/architecture.md), [technology stack](docs/architecture/tech-stack.md), [decisions](docs/architecture/decisions.md) |
| Data warehouse | [Overview](docs/analytics/README.md), [demo script](docs/analytics/demo-script.md), [pipeline](analytics/README.md) |
| API | [API reference](docs/api/api.md) |
| Database | [Data model](docs/data/database.md) |
| Backend and frontend | [Backend](docs/backend/backend.md), [frontend](docs/frontend/frontend.md), [design system](docs/frontend/design.md) |
| Operations | [Local development](docs/operations/local-development.md), [deployment](docs/operations/deployment.md) |
| Testing | [Testing strategy](docs/testing/testing.md) |
| Roadmap | [Roadmap](project-management/roadmap.md), [tasks](project-management/tasks.md) |
