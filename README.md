# University Facility & Classroom Issue Management System

Production-oriented, modular-monolith web application for reporting, reviewing, assigning, and resolving university facility issues.

## Project scope

The initial deployment serves the Computer Science Department, but departments, buildings, floors, rooms, and issue categories must remain configurable. Do not hardcode the initial department name, building layout, or room count.

## Technology

- Frontend: Next.js 16 (App Router), TypeScript, Tailwind CSS 4, shadcn/ui-style components, React Hook Form, Zod, TanStack Query, Recharts, Lucide.
- Backend: Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 async, PostgreSQL 17, Alembic, PyJWT, pwdlib/Argon2.
- Image storage: **local object storage** with short-lived signed URLs (ADR-005). AWS S3 is deferred until AWS work is authorized.
- Deployment artifacts: Docker, `compose.prod.yaml`, Nginx template (`deploy/nginx/`). Nothing has been deployed.
- Architecture: modular monolith.

## Quick start (local)

```bash
cp .env.example .env          # set JWT_SECRET (32+ chars) and optional SEED_* values
docker compose up -d --build  # http://localhost:3000 (UI), http://localhost:8000/docs (API)
docker compose exec backend python -m app.cli seed --demo
```

Full instructions: `docs/operations/local-development.md`.

## Verification

```bash
docker compose exec backend sh -c "ruff check . && ruff format --check . && pytest -q"
docker compose exec -T backend python scripts/smoke_test.py   # API journey against the demo seed
cd frontend && npm run typecheck && npm run lint && npm test && npm run build   # Node 22
```

## Documentation map

- `CLAUDE.md`: primary Claude Code project instructions.
- `.claude/`: Claude Code agents, skills, rules, settings, and hook guidance.
- `docs/product/`: product requirements and functional requirements.
- `docs/architecture/`: system architecture, stack, and decisions.
- `docs/data/`: database model and data governance.
- `docs/api/`: REST API conventions and endpoint inventory.
- `docs/security/`: security, authorization, and threat controls.
- `docs/frontend/` and `docs/backend/`: implementation conventions.
- `docs/operations/`: local development, deployment, and configuration.
- `docs/testing/`: testing strategy and acceptance criteria.
- `project-management/`: roadmap, implementation plan, tasks, progress, and changelog.

## Status

Phases 1–7 are implemented and verified locally. Phase 8 is partly done: automated tests and production container artifacts exist, but there is no Playwright suite and nothing is deployed. See `project-management/progress.md` for status and the items awaiting owner approval.
