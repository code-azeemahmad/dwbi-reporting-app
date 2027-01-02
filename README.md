# University Facility & Classroom Issue Management System

A web application for reporting, reviewing and resolving facility problems across a university's departments, with a data warehouse and business intelligence platform built on its data.

**Live website: [facultyissues.vercel.app](https://facultyissues.vercel.app)**

- **The application:** teachers report issues with photographs. Their department's chairman reviews each one, approves it and sees the repair through, and the teacher can follow it until it is closed. Every status change is recorded with who made it, when and why.
- **The analytics platform:** a tested pipeline moves the data through a data lake, a lakehouse, a data vault and a star schema. Dashboards, a self-service explorer and a monthly report inside the application read the result.

The project was built for a data warehousing and business intelligence course. It runs on Vercel, and its warehouse is refreshed every night. The seed data covers 15 departments. Departments, buildings, floors, rooms and issue categories are configured in the application, not in code.

![Next.js 16](https://img.shields.io/badge/Next.js-16-black)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1)
![dbt 1.12](https://img.shields.io/badge/dbt-1.12-FF694B)
![Delta Lake](https://img.shields.io/badge/Delta_Lake-lakehouse-00ADD4)
![DuckDB 2](https://img.shields.io/badge/DuckDB-2-FFF000)
![Deployed on Vercel](https://img.shields.io/badge/Deployed_on-Vercel-black)

## Contents

- [Features](#features)
- [Roles](#roles)
- [Issue lifecycle](#issue-lifecycle)
- [Architecture](#architecture)
- [Data warehouse](#data-warehouse)
- [Business intelligence](#business-intelligence)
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
- **Spoken reports:** say or type a problem in one go, in English or Urdu, and the form fills itself in for you to check. Speaking needs a browser with speech recognition, such as Chrome or Edge.
- **Instant photo:** a camera inside the app; tap for a photo or hold for a video of up to 15 seconds. It uploads at once and is not saved on the phone. Needs HTTPS (or `localhost`).
- **Review:** the chairman approves, rejects, marks as duplicate, starts and closes work; resolved or closed issues can be reopened.
- **Maintenance:** the chairman sends an approved issue to a maintenance officer, who allocates workers and reports progress until the repair is done.
- **Urgent issues:** the chairman is emailed about financial requests and critical issues. Financial requests can carry cost details and PDF supporting documents.
- **Discussion:** comments are visible to the reporter, shared between the chairman and the maintenance officer, or private notes for the chairman and administrators.
- **Dashboards:** role-specific views of status, priority, category, room, six-month trend, delayed issues and average resolution time. Every chart also has a table view.
- **Analytics:** dashboards, a self-service explorer and a printable monthly report, read from the data warehouse. See [Business intelligence](#business-intelligence).
- **Questions in everyday language:** chairmen and the administrator ask, for example, "What is the total number of classrooms?" and get the figure, a chart and how the question was understood. Uses LangChain and LangGraph with a local Ollama model or Gemini.
- **Notifications:** in-app for workflow events, with optional email over SMTP.
- **Accounts:** teacher sign-up with a verified staff email and a searchable department list, password reset, and a page to review and end active sessions.
- **Administration:** departments, buildings, floors, rooms, categories, users and roles.

## Roles

Teachers and chairmen belong to one department. Each department has at most one chairman.

| Role | What they can do |
|---|---|
| Teacher | Report issues and follow their own reports. Cannot see other teachers' reports. |
| Chairman | Handle every issue in their department from review to closing, see its dashboards, and report issues. |
| Maintenance officer | Repair the issues that chairmen of any department send: allocate workers, report progress, and mark the work resolved. Belongs to no department and sees no other issues. |
| System administrator | Manage organisation data, categories and users. Has read-only access to issues in all departments. |

## Issue lifecycle

```mermaid
stateDiagram-v2
    state "Under review" as UnderReview
    state "With maintenance" as Assigned
    state "In progress" as InProgress

    [*] --> Submitted
    Submitted --> UnderReview
    UnderReview --> Approved
    Approved --> Assigned: sent to an officer
    Assigned --> Approved: returned or taken back
    Assigned --> InProgress: workers allocated
    Approved --> InProgress: without an officer
    InProgress --> Resolved
    Resolved --> Closed

    Submitted --> Rejected
    Submitted --> Duplicate
    UnderReview --> Rejected
    UnderReview --> Duplicate

    Resolved --> UnderReview: reopen
    Closed --> UnderReview: reopen
```

Rejecting, marking as duplicate, returning and reopening require a reason. The backend checks each transition against the user's role; the full matrix is in the [issue lifecycle](docs/workflows/issue-lifecycle.md).

## Architecture

The application is a modular monolith: one Next.js frontend, one FastAPI backend and one PostgreSQL database. The data pipeline is a separate program that only reads from that database and writes to a warehouse of its own.

```mermaid
flowchart LR
    Browser["Browser<br/>Next.js UI"] -->|"REST /api/v1<br/>HttpOnly cookies"| API["FastAPI backend"]
    API --> DB[("Application database<br/>PostgreSQL")]
    API --> Storage[("Private object storage<br/>local or Supabase")]
    API -.->|optional| SMTP["SMTP server"]
    Browser -->|"short-lived signed URLs"| Storage
    DB -->|"read-only"| Pipeline["Data pipeline<br/>DuckDB, Delta Lake, dbt"]
    Pipeline --> WH[("Data warehouse<br/>PostgreSQL")]
    WH -->|"read-only login"| API
```

With local storage, the backend itself serves the signed URLs. If the warehouse is unavailable, only the Analytics page is affected.

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, shadcn/ui-style components |
| Forms and data | React Hook Form, Zod, TanStack Query, Recharts |
| Backend | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 (async), Alembic |
| Assistant | LangGraph, LangChain, Ollama (local) or Gemini |
| Application database | PostgreSQL 17 locally, or Supabase PostgreSQL |
| File storage | Local filesystem, or a private Supabase Storage bucket |
| Data pipeline | Parquet, Delta Lake, DuckDB, dbt |
| Data warehouse | PostgreSQL 17 locally, Neon PostgreSQL for the live site |
| Testing | pytest, Vitest, Playwright, dbt tests |
| Hosting and automation | Vercel, GitHub Actions; Docker Compose and Nginx for self-hosting |

## Data warehouse

The application's database mostly describes the present. The warehouse adds history and combines three sources: the application, a room register and repair work orders (both CSV files).

```mermaid
flowchart LR
    S["Application database<br/>Room register (CSV)<br/>Work orders (CSV)"] --> B["Bronze: data lake<br/>raw files"]
    B --> L["Silver: lakehouse<br/>Delta tables"]
    L --> V["Data vault<br/>full history"]
    V --> M["Star schema<br/>4 facts, 9 dimensions"]
    M --> T{"200 data<br/>tests"}
    T -->|pass| P["Published<br/>to the dashboards"]
    T -->|fail| K["Last good data<br/>stays online"]
```

### Layers

| Layer | Its job | Built with |
|---|---|---|
| Data lake (bronze) | Keeps a copy of the extracted data for every run | Parquet and CSV files |
| Lakehouse (silver) | Checks types and rules, removes duplicates, keeps older versions (time travel) | Delta Lake, DuckDB |
| Data vault | Joins the sources in hubs, links and satellites, and never overwrites a change | dbt, PostgreSQL |
| Star schema (mart) | Makes questions short and fast | dbt, PostgreSQL |

### Fact tables

The facts share conformed dimensions for date, department, room and category, following a Kimball [bus matrix](docs/analytics/bus-matrix.md).

| Fact table | Type | One row is |
|---|---|---|
| `fct_issue_lifecycle` | Accumulating snapshot | One issue, updated as it moves on |
| `fct_status_transition` | Transaction | One status change |
| `fct_open_issue_daily` | Periodic snapshot | One open issue at the end of one day |
| `fct_work_order` | Transaction | One repair job |

### Concepts implemented

- **Dimensional modelling:** surrogate keys, type 1 and type 2 slowly changing dimensions, and role-playing, junk, degenerate and conformed dimensions.
- **Data vault:** effectivity satellites, a point-in-time table and a business vault.
- **Safe loading:** runs can be repeated without duplicates. The status history is loaded incrementally when the lake is kept between runs.
- **Data quality:** bad rows in the CSV files are set aside with a reason. A new star schema replaces the old one in a single transaction, and only after every data test passes.
- **Privacy:** only listed columns are read. Names, email addresses and free text never enter the warehouse, and reporters appear as keyed hashes.

The [concepts guide](docs/analytics/concepts.md) explains why each part is there.

## Business intelligence

The BI layer is part of the application, so users sign in once and the same access rules apply. Every measure and dimension is defined once, in a [semantic model](backend/app/analytics/semantic_model.py), so each page shows the same value for the same measure.

- **Dashboards:** overview, classrooms, problems, performance and repair costs, with trends, heatmaps, filters and CSV export. The administrator can also compare departments and see the state of the data pipeline.
- **Explorer:** self-service OLAP with slice, dice, drill-down, roll-up, pivot and cross-filtering. A view can be shared by its link, and the administrator can see the SQL behind an answer.
- **Monthly report:** a printable comparison of a month with the one before, for a department or the whole university.
- **Assistant:** questions in English or Urdu. The language model only chooses which figure to look up; the numbers always come from the warehouse, with the same access rules ([ADR-025](docs/architecture/decisions.md)).
- **Correct totals:** measures from different facts are combined by drill-across. Averages and percentages are calculated again for each total, and the explorer refuses splits that have no meaning.

Chairmen see their own department and the administrator sees the university. Teachers have no access to analytics. The API checks this, and row-level security in the warehouse checks it again.

> [!NOTE]
> The issues, room register and work orders shown in the analytics are generated sample data (about 6,000 issues over 18 months). They say nothing about a real university.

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

### Set up the data warehouse

This is optional. Without it, only the Analytics page is unavailable. The steps assume the application is running and seeded.

1. In `.env`, set `WAREHOUSE_ETL_PASSWORD`, `WAREHOUSE_READER_PASSWORD` and `ANALYTICS_HASH_KEY`, each at least 16 characters. Then apply the change.

   ```bash
   docker compose up -d
   ```

2. Add the sample issues and write the two CSV sources that go with them. The issues go into whichever database the backend uses.

   ```bash
   docker compose exec backend python -m app.cli seed-sample
   docker compose exec backend python -m app.cli export-sample-sources
   ```

3. Build the pipeline image and run the pipeline.

   ```bash
   docker compose --profile analytics build analytics
   docker compose --profile analytics run --rm analytics run
   ```

4. Sign in as a chairman or the administrator and open **Analytics**.

The [pipeline guide](analytics/README.md) covers the other commands, such as run history, queries on older lakehouse versions and the lineage graph.

### Set up the assistant

This is optional. Without it, the question box does not appear, and spoken reports use the teacher's own words. Questions also need the data warehouse.

1. Install [Ollama](https://ollama.com) and download the model.

   ```bash
   ollama pull qwen3:0.6b
   ```

2. In `.env`, set `AI_PROVIDER=ollama` and `COMPOSE_PROFILES=assistant`, then run `docker compose up -d`. The profile starts a small relay, because containers cannot reach an Ollama that listens only on your computer.

To use Gemini instead, set `AI_PROVIDER=gemini` and `GEMINI_API_KEY`. Questions and spoken reports are then sent to Google; query results are not.

### Demo accounts

All demo accounts use the password you set in `SEED_DEMO_PASSWORD`; replace them with real accounts before real use. The seed command refuses to create them in production.

| Email | Role |
|---|---|
| `teacher@example.edu`, `teacher2@example.edu` | Teacher |
| `chairman@example.edu` | Chairman of Computer Science |
| `maintenance@example.edu` | Maintenance officer |
| `chairman.<code>@example.edu`, e.g. `chairman.civ@example.edu` | Chairman of each other department |

To sign in as system administrator, use your `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD`.

### Common commands

```bash
docker compose logs -f backend                                 # follow the API logs
docker compose exec backend alembic upgrade head               # apply migrations
docker compose exec backend python -m app.cli cleanup-uploads  # delete expired, unattached uploads
docker compose exec backend python -m app.cli purge-sample     # remove the sample issues
docker compose --profile analytics run --rm analytics run      # refresh the local data warehouse
docker compose --profile analytics run --rm analytics status   # show the last pipeline runs
docker compose down                                            # stop the stack and keep its data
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
| `WAREHOUSE_ETL_PASSWORD`, `WAREHOUSE_READER_PASSWORD` | For analytics | Warehouse logins of the pipeline and of the API |
| `ANALYTICS_HASH_KEY` | For analytics | Turns reporters into pseudonyms; changing it makes every reporter look new |
| `HOSTED_WAREHOUSE_ADMIN_URL` | No | Admin login of a hosted warehouse, for the `analytics-hosted` service |
| `AI_PROVIDER` | No | `none` (default), `ollama` or `gemini` |
| `OLLAMA_MODEL`, `GEMINI_MODEL` | No | The language model to use |
| `GEMINI_API_KEY` | With `gemini` | Google API key; must stay on the server |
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

Pipeline tests, which create and drop their own databases on the local server:

```bash
docker compose --profile analytics run --rm --entrypoint pytest analytics -q
```

Every pipeline run also performs its 200 data tests before publishing.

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
├── .github/workflows/        Nightly warehouse refresh
├── analytics/
│   ├── dbt/                  Data vault and star schema models, data tests
│   ├── pipeline/             Extraction, lake, lakehouse, loading, publishing
│   └── tests/                Pipeline tests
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
├── compose.prod.yaml         Self-hosted production stack
└── vercel.json               Vercel services, routing and headers
```

## Security

- The backend enforces role and department checks on protected operations. Frontend guards are only for usability.
- Passwords are hashed with Argon2. Sessions use HttpOnly cookies, short-lived access tokens and rotating refresh tokens.
- State-changing requests are checked against the allowed origins, and sign-in and email code requests are rate limited.
- Uploads are validated by file signature and size, and stored under server-generated names. Files are served only through short-lived signed URLs.
- Database tables have row-level security that denies direct access from Supabase client roles.
- The API reads the warehouse with a read-only login. Row-level security returns no rows until the API sets the scope of the request.

Never commit `.env` files or real credentials. See the [security documentation](docs/security/security.md) for details.

## Deployment

### Vercel

The live application, at [facultyissues.vercel.app](https://facultyissues.vercel.app), is one Vercel project with two services on one domain, defined in [`vercel.json`](vercel.json).

```mermaid
flowchart LR
    User["Browser"] --> V{"Vercel"}
    V -->|"/api/*"| BE["FastAPI service"]
    V -->|"everything else"| FE["Next.js service"]
    BE --> SB[("Supabase<br/>database and files")]
    BE -->|"read-only"| N[("Neon<br/>data warehouse")]
    GH["GitHub Actions<br/>nightly pipeline"] --> N
    SB -->|"read-only"| GH
```

- **Same origin:** the frontend and the API share a domain, so the sign-in cookies stay first-party.
- **Region:** functions run in Mumbai, close to the application database.
- **Releases:** apply any new migration, then run `vercel deploy --prod`. Pushing to GitHub does not deploy, and Vercel does not run migrations.
- **Uploads:** files are limited to 4 MB on Vercel because of its request size limit. The default elsewhere is 10 MB.
- **Nightly refresh:** a [GitHub Actions workflow](.github/workflows/refresh-warehouse.yml) is scheduled for about 02:17 Pakistan time and can also be started by hand. If a run fails, the site keeps the last good data. Each of these runs starts with an empty lake; the lasting history is in the data vault.

The [deployment guide](docs/operations/deployment.md) covers settings, checks and rollback.

### Your own server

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

All planned features are implemented and covered by automated tests. The application is live at [facultyissues.vercel.app](https://facultyissues.vercel.app), with a hosted warehouse on Neon.

Outstanding work:

- Replace the placeholder rooms and demo chairmen with the real ones.
- Configure an SMTP service for email.
- Try the in-app camera on real Android and iPhone devices.

The [progress log](project-management/progress.md) and [changelog](project-management/changelog.md) have the history.

## Documentation

| Topic | Location |
|---|---|
| Product requirements | [PRD](docs/product/PRD.md), [functional requirements](docs/product/requirements.md) |
| Architecture | [Overview](docs/architecture/architecture.md), [technology stack](docs/architecture/tech-stack.md), [decisions](docs/architecture/decisions.md) |
| Data warehouse | [Overview](docs/analytics/README.md), [architecture](docs/analytics/architecture.md), [data vault](docs/analytics/data-vault.md), [star schema](docs/analytics/star-schema.md), [bus matrix](docs/analytics/bus-matrix.md) |
| Data reference | [Source to target](docs/analytics/source-to-target.md), [data dictionary](docs/analytics/data-dictionary.md) |
| Analytics guides | [Concepts](docs/analytics/concepts.md), [demo script](docs/analytics/demo-script.md), [pipeline](analytics/README.md) |
| API | [API reference](docs/api/api.md) |
| Database | [Data model](docs/data/database.md) |
| Backend and frontend | [Backend](docs/backend/backend.md), [frontend](docs/frontend/frontend.md), [design system](docs/frontend/design.md) |
| Operations | [Local development](docs/operations/local-development.md), [deployment](docs/operations/deployment.md) |
| Testing | [Testing strategy](docs/testing/testing.md) |
| Roadmap | [Roadmap](project-management/roadmap.md), [tasks](project-management/tasks.md) |
