# Backend Engineering Guide

## Stack

Python, FastAPI, Pydantic, SQLAlchemy 2.0 async, PostgreSQL, Alembic, PyJWT, pwdlib/Argon2, boto3.

## Proposed package boundaries

- `app/main.py`
- `app/core/`: config, security, permissions, exceptions, logging
- `app/db/`: async session and metadata/base
- `app/models/`: SQLAlchemy models
- `app/schemas/`: Pydantic contracts
- `app/api/v1/`: router and endpoint modules
- `app/services/`: business logic
- `app/dependencies/`: auth, session, permission dependencies
- `alembic/`
- `tests/`

## Engineering rules

- Keep routers thin.
- Put domain behavior in service modules.
- Use dependency injection for sessions, authenticated users, and permissions.
- Use async DB operations consistently.
- Keep ORM models separate from Pydantic schemas.
- Never return ORM entities directly.
- Use transactions for coupled writes.
- Add indexes based on query patterns and required fields.
- Paginate issue listings.
- Avoid N+1 queries.
- Use Alembic for every schema change.
- Do not add a generic repository layer without a demonstrated need.

## Domain service candidates

Authentication, user administration, organization configuration, issue lifecycle, image authorization/storage, comments, assignments, notifications, dashboard aggregation.

## Error handling

Use a consistent API error envelope. Distinguish validation, authentication, authorization, missing resource, conflict/invalid transition, and unexpected server errors. Do not leak stack traces or secrets to clients.
