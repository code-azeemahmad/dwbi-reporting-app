# Backend rules

- Python + FastAPI + Pydantic + SQLAlchemy 2.0 async + PostgreSQL.
- Use async database operations consistently.
- Keep API routers thin; business rules belong in service modules.
- Use dependency injection for sessions, current user, and permissions.
- Separate ORM models from Pydantic request/response schemas.
- Never return SQLAlchemy ORM objects directly as API responses.
- Use Alembic for all schema changes.
- Use transactions for multi-record operations that must succeed or fail together.
- Add pagination, filtering, sorting, and appropriate indexes to list/report endpoints.
- Avoid N+1 queries and unnecessary repository abstractions.
- Use consistent error response shapes and correct HTTP status codes.
