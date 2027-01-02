# Technology Stack

## As implemented (versions pinned in `backend/requirements*.txt` and `frontend/package-lock.json`)

| Layer | Technology |
|---|---|
| Frontend | Next.js 16.5 (App Router, Cache Components), React 19, TypeScript strict |
| Styling/UI | Tailwind CSS 4, shadcn/ui-style components on `radix-ui`, `sonner` toasts, Lucide icons |
| Forms/validation | React Hook Form 7, Zod 4 |
| Server state | TanStack Query 5 |
| Charts | Recharts 3 (every chart also has a table view) |
| Backend | Python 3.12, FastAPI, Pydantic 2, pydantic-settings |
| Assistant (ADR-025) | LangGraph, LangChain; Ollama locally, Gemini on the live site |
| ORM / DB | SQLAlchemy 2.1 async + asyncpg, PostgreSQL 17 |
| Migrations | Alembic (async template) |
| Auth | PyJWT (HS256 access tokens), opaque rotating refresh tokens, pwdlib Argon2 |
| Image storage | **Local object storage** behind an `ObjectStorage` interface, with HMAC-signed short-lived URLs (ADR-005). S3 + boto3 is deferred until AWS work is authorized |
| Containers | Docker, Docker Compose (`compose.yaml` for development, `compose.prod.yaml` for production) |
| Reverse proxy/TLS | Nginx template in `deploy/nginx/` |
| Backend tests / lint | pytest + pytest-asyncio + httpx; ruff (lint and format) |
| Frontend tests / lint | Vitest + Testing Library (jsdom); ESLint (Next config) + Prettier |
| E2E tests | Playwright: planned, not yet added (see `project-management/tasks.md`) |

Runtime versions: Node 22 (Docker image and `.nvmrc`) and Python 3.12 (Docker image). The package manager is npm.

## Dependency policy

- Pin dependencies using the repository's lockfile and requirements workflow.
- Avoid adding packages when existing stack capabilities are sufficient.
- Document the reason for every material dependency addition.
- Do not silently replace an approved technology: S3 was replaced by local storage only at the user's instruction, and the replacement is reversible (ADR-005).
