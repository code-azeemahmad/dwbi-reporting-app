"""Shared fixtures.

DB-backed tests need TEST_DATABASE_URL (set in compose.yaml). The test database is
created if missing, reset, and migrated with Alembic once per session; tables are
truncated after each test. Without TEST_DATABASE_URL those tests are skipped.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
import pytest_asyncio
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from alembic import command
from app.core.config import Settings
from app.db.base import DB_SCHEMA, Base
from app.main import create_app
from tests.factories import DEFAULT_PASSWORD

# Nothing listens on port 1, so connections are refused quickly.
UNREACHABLE_DATABASE_URL = "postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none"
TEST_JWT_SECRET = "test-secret-" + "x" * 40  # noqa: S105
BACKEND_ROOT = Path(__file__).resolve().parents[1]
ALLOWED_ORIGIN = "http://localhost:3000"


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "test",
        "database_url": UNREACHABLE_DATABASE_URL,
        "cors_origins": ALLOWED_ORIGIN,
        "jwt_secret": TEST_JWT_SECRET,
        "local_storage_root": "/tmp/facility-test-objects",  # noqa: S108
        # Pinned: the container may carry STORAGE_BACKEND=supabase for the running app,
        # and tests must never write to the real bucket.
        "storage_backend": "local",
        # Tests open their own connections; no background warm-up racing the fixtures.
        "db_pool_warmup": False,
        "supabase_url": None,
        "supabase_secret_key": None,
        # Pinned for the same reason: tests must never send real email.
        "smtp_host": None,
        # Pinned: tests use a scripted model, never a real one.
        "ai_provider": "none",
        # Pinned: only the analytics tests have a warehouse, and never the real one.
        "warehouse_database_url": None,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


async def _client_for(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Client whose database is deliberately unreachable."""
    app = create_app(make_settings())
    async with app.router.lifespan_context(app):
        async for c in _client_for(app):
            yield c


# --- Database-backed fixtures ---------------------------------------------------------


async def _ensure_database(url: str) -> None:
    target = make_url(url)
    admin = create_async_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as conn:
            exists = await conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": target.database}
            )
            if not exists:
                await conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    finally:
        await admin.dispose()


async def _reset_schema(url: str) -> None:
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.execute(text(f'DROP SCHEMA IF EXISTS "{DB_SCHEMA}" CASCADE'))
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
    await engine.dispose()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set; run inside Docker Compose for DB tests")
    if "supabase" in (make_url(url).host or ""):
        # The suite drops schemas and truncates tables: never against a shared database.
        pytest.exit("TEST_DATABASE_URL points at Supabase; use the local db service", 2)
    await _ensure_database(url)
    await _reset_schema(url)
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    await asyncio.to_thread(command.upgrade, cfg, "head")
    return url


_KEEP_TABLES = {"roles"}  # reference data inserted by the migration


@asynccontextmanager
async def running_app(
    database_url: str, tmp_path: Path, **overrides: object
) -> AsyncIterator[FastAPI]:
    """The app on the test database, whose tables are emptied afterwards."""
    application = create_app(
        make_settings(
            database_url=database_url, local_storage_root=str(tmp_path / "objects"), **overrides
        )
    )
    async with application.router.lifespan_context(application):
        yield application
        tables = ", ".join(
            f'"{t.schema}"."{t.name}"'
            for t in Base.metadata.sorted_tables
            if t.name not in _KEEP_TABLES
        )
        async with application.state.sessionmaker() as session:
            await session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
            await session.commit()


@pytest.fixture
async def app(test_database_url: str, tmp_path: Path) -> AsyncIterator[FastAPI]:
    async with running_app(test_database_url, tmp_path) as application:
        yield application


@pytest.fixture
async def db(app: FastAPI) -> AsyncIterator[AsyncSession]:
    async with app.state.sessionmaker() as session:
        yield session


ClientFactory = Callable[[], Awaitable[AsyncClient]]


@pytest.fixture
async def make_client(app: FastAPI) -> AsyncIterator[ClientFactory]:
    clients: list[AsyncClient] = []

    async def factory() -> AsyncClient:
        c = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        clients.append(c)
        return c

    yield factory
    for c in clients:
        await c.aclose()


@pytest.fixture
async def anon(make_client: ClientFactory) -> AsyncClient:
    return await make_client()


LoginAs = Callable[..., Awaitable[AsyncClient]]


@pytest.fixture
def login_as(make_client: ClientFactory) -> LoginAs:
    async def _login(user, password: str = DEFAULT_PASSWORD) -> AsyncClient:
        c = await make_client()
        response = await c.post(
            "/api/v1/auth/login", json={"email": user.email, "password": password}
        )
        assert response.status_code == 200, response.text
        return c

    return _login
