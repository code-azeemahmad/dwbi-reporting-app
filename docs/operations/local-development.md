# Local Development

## Prerequisites

- Docker with Compose v2.
- Optional, for running tooling outside containers: Node.js 22 (`frontend/.nvmrc`; Vitest's jsdom needs 20.19 or later) and Python 3.12.

## First run

```bash
cp .env.example .env
# Fill in JWT_SECRET (at least 32 characters) and, optionally, SEED_* values:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

docker compose up -d --build                         # db, backend (runs alembic upgrade head), frontend
docker compose exec backend python -m app.cli seed --demo   # initial admin plus demo department and users
```

| Service | URL | Notes |
|---|---|---|
| frontend | http://localhost:3000 | Next.js dev server with hot reload |
| backend | http://localhost:8000 (`/docs` for OpenAPI) | uvicorn `--reload`; source is bind-mounted |
| db | localhost:5432 | PostgreSQL 17. All ports are bound to 127.0.0.1 only |

Seeding is idempotent. `seed` creates the admin from `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD`. `seed` also creates the 15 departments with sign-up domain `uet.edu.pk`, their buildings, floors and rooms, and the categories; an existing department is never modified. Rooms outside Computer Science are placeholders. `--demo` adds two Computer Science teachers (`teacher@` and `teacher2@example.edu`) and a chairman for each department that has none: `chairman@example.edu` for Computer Science, `chairman.<code>@example.edu` (such as `chairman.civ@example.edu`) for the others. Their password is `SEED_DEMO_PASSWORD`. The seed data is sample data only; nothing in the application code depends on it.

## Environment variables

| Variable | Purpose |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT` | Local database |
| `DATABASE_URL` | Optional. Supabase session pooler URL (`postgresql+asyncpg://...:5432/postgres?ssl=require`). Blank means the local `db` service. Tests always use the local database |
| `STORAGE_BACKEND` | `local` (default, filesystem) or `supabase` (private bucket) |
| `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_STORAGE_BUCKET` | Supabase Storage. The secret key is server-only. Bucket names must start with `dwbi_project-` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | Email for key events. Off while `SMTP_HOST` is empty. Tests never send email |
| `APP_PUBLIC_URL` | Optional. Web app URL used in email links; defaults to the first `CORS_ORIGINS` entry |
| `BACKEND_PORT`, `FRONTEND_PORT` | Published ports |
| `CORS_ORIGINS` | Comma-separated browser origins. Also used by the CSRF origin check |
| `NEXT_PUBLIC_API_BASE_URL` | Backend URL as seen by the browser (inlined into the bundle) |
| `JWT_SECRET` | Required, at least 32 characters |
| `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`, `SEED_DEMO_PASSWORD` | Optional seed inputs |

Teacher sign-up is closed until an administrator adds email domains to a department (Admin → Organization). Without SMTP, sign-up and reset codes are printed in the backend log (`docker compose logs backend`) in local/test only.

Backend settings with defaults (`backend/app/core/config.py`): `ACCESS_TOKEN_TTL_MINUTES`, `REFRESH_TOKEN_TTL_DAYS`, `LOGIN_RATE_LIMIT_*`, `DB_CONNECT_TIMEOUT_SECONDS` (20), `LOCAL_STORAGE_ROOT`, `SIGNED_URL_TTL_SECONDS`, `UPLOAD_MAX_BYTES`, `UPLOAD_MAX_IMAGES_PER_ISSUE`, `UPLOAD_MAX_DOCUMENTS_PER_ISSUE` (5), `SMTP_TIMEOUT_SECONDS` (10), `SESSION_IDLE_TIMEOUT_HOURS` (72), `OTP_TTL_MINUTES` (10), `OTP_MAX_ATTEMPTS` (5), `OTP_RESEND_COOLDOWN_SECONDS` (60), `OTP_REQUEST_RATE_LIMIT` (30), `OTP_VERIFY_RATE_LIMIT` (60), `OTP_EMAIL_RATE_LIMIT` (5), `UPLOAD_MAX_PENDING_PER_USER`, `UPLOAD_PENDING_TTL_HOURS`, `DELAY_THRESHOLD_DAYS`.

## Everyday commands

```bash
# Backend: lint, format check, tests (the tests create and migrate a separate *_test database)
docker compose exec backend sh -c "ruff check . && ruff format --check . && pytest -q"

# Migrations
docker compose exec backend alembic revision --autogenerate -m "describe change"
docker compose exec backend alembic upgrade head
docker compose exec backend alembic check          # fails if the models and migrations disagree

# Frontend (inside the container, or on the host with Node 22)
docker compose exec frontend sh -c "npm run typecheck && npm run lint && npm test"
npm run build                                        # production build check

# Housekeeping: delete unattached uploads past their TTL
docker compose exec backend python -m app.cli cleanup-uploads
```

Uploaded images are stored in the `object-data` Docker volume (local object storage, ADR-005). `docker compose down -v` deletes the database and all uploaded files.

## Safety

Never run migrations against production or connect to AWS unless explicitly authorized. Do not print secret values when inspecting environment configuration.

## Trying the in-app camera

Browsers allow the camera only over HTTPS or on `localhost`, so `http://<computer's address>:3000` does not work on a phone.

- **On this computer:** open http://localhost:3000 with a webcam connected.
- **On an Android phone:** turn on USB debugging, connect the phone by USB, open `chrome://inspect/#devices` in Chrome on the computer, and choose **Port forwarding**: 3000 → `localhost:3000` and 8000 → `localhost:8000`. Then open http://localhost:3000 in Chrome on the phone.
- **On an iPhone:** only a site served over HTTPS works.

With Supabase Storage, run `python -m app.cli init-storage` once after upgrading; it adds the video types to an existing bucket.
