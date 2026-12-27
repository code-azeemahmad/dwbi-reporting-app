# ruff: noqa: S608 - the only interpolated value is the constant schema name
"""Upgrading a database that still has officers, maintenance staff and assigned issues."""

import asyncio
import os
import uuid

import pytest
from alembic.config import Config
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from alembic import command
from tests.conftest import BACKEND_ROOT, _ensure_database, _reset_schema

BEFORE = "bc4dde78a96d"
AFTER = "c3a9f1d27b60"
S = "dwbi_project"


@pytest.fixture
async def old_db(test_database_url: str):
    """(engine, alembic config) of a separate database at the previous revision."""
    base = make_url(os.environ["TEST_DATABASE_URL"])
    url = base.set(database=f"{base.database}_migration").render_as_string(hide_password=False)
    await _ensure_database(url)
    await _reset_schema(url)
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    await asyncio.to_thread(command.upgrade, cfg, BEFORE)
    engine = create_async_engine(url)
    yield engine, cfg
    await engine.dispose()


async def _run(engine: AsyncEngine, sql: str, **params):
    async with engine.begin() as conn:
        result = await conn.execute(text(sql), params)
        return result.all() if result.returns_rows else None


async def _person(engine: AsyncEngine, name: str, dept: uuid.UUID, *roles: str) -> uuid.UUID:
    uid = uuid.uuid4()
    await _run(
        engine,
        f"INSERT INTO {S}.users (id, full_name, email, hashed_password) VALUES (:i, :n, :e, 'x')",
        i=uid,
        n=name,
        e=f"{name}@example.edu",
    )
    for role in roles:
        await _run(
            engine,
            f"INSERT INTO {S}.user_roles (id, user_id, role_id, department_id) "
            f"SELECT gen_random_uuid(), :u, id, :d FROM {S}.roles WHERE name = :r",
            u=uid,
            d=dept,
            r=role,
        )
    return uid


async def _department(engine: AsyncEngine) -> uuid.UUID:
    dept = uuid.uuid4()
    await _run(
        engine, f"INSERT INTO {S}.departments (id, name, code) VALUES (:i, 'Old', 'OLD')", i=dept
    )
    return dept


async def test_upgrade_converts_old_roles_and_assigned_issues(old_db) -> None:
    engine, cfg = old_db
    dept = await _department(engine)
    teacher = await _person(engine, "teacher", dept, "teacher")
    officer = await _person(engine, "officer", dept, "convenience_officer")
    await _person(engine, "both", dept, "teacher", "maintenance_staff")
    staff = await _person(engine, "staff", dept, "maintenance_staff")
    await _person(engine, "chairman", dept, "chairman")
    category, issue = uuid.uuid4(), uuid.uuid4()
    await _run(
        engine, f"INSERT INTO {S}.issue_categories (id, name) VALUES (:i, 'Lights')", i=category
    )
    await _run(
        engine,
        f"INSERT INTO {S}.issues (id, issue_number, department_id, category_id, created_by, "
        "title, description, priority, status) "
        "VALUES (:i, 'OLD-1', :d, :c, :u, 't', 'd', 'low', 'assigned')",
        i=issue,
        d=dept,
        c=category,
        u=teacher,
    )
    await _run(
        engine,
        f"INSERT INTO {S}.issue_status_history (id, issue_id, changed_by, old_status, new_status) "
        "VALUES (gen_random_uuid(), :i, :u, 'approved', 'assigned')",
        i=issue,
        u=officer,
    )
    await _run(
        engine,
        f"INSERT INTO {S}.issue_assignments (id, issue_id, assigned_to, assigned_by, assigned_at) "
        "VALUES (gen_random_uuid(), :i, :s, :o, now())",
        i=issue,
        s=staff,
        o=officer,
    )

    await asyncio.to_thread(command.upgrade, cfg, AFTER)

    assert await _run(engine, f"SELECT status FROM {S}.issues") == [("approved",)]
    history = await _run(
        engine,
        f"SELECT old_status, new_status, changed_by, reason FROM {S}.issue_status_history "
        "ORDER BY old_status",
    )
    assert history == [
        ("approved", "assigned", officer, None),
        ("assigned", "approved", officer, "Assignment step removed"),
    ]
    active = await _run(engine, f"SELECT email, is_active FROM {S}.users ORDER BY email")
    assert {email.split("@")[0]: on for email, on in active} == {
        "both": True,  # still a teacher
        "chairman": True,
        "officer": False,
        "staff": False,
        "teacher": True,
    }
    roles = await _run(engine, f"SELECT name FROM {S}.roles ORDER BY name")
    assert [r[0] for r in roles] == ["chairman", "system_admin", "teacher"]

    # And back: the old structure returns, with its protection.
    await asyncio.to_thread(command.downgrade, cfg, BEFORE)
    restored = await _run(
        engine, "SELECT relrowsecurity FROM pg_class WHERE relname = 'issue_assignments'"
    )
    assert restored == [(True,)]
    assert len(await _run(engine, f"SELECT 1 FROM {S}.roles")) == 5


async def test_upgrade_stops_when_a_department_has_two_chairmen(old_db) -> None:
    engine, cfg = old_db
    dept = await _department(engine)
    await _person(engine, "one", dept, "chairman")
    await _person(engine, "two", dept, "chairman")

    with pytest.raises(RuntimeError, match="more than one chairman in: OLD"):
        await asyncio.to_thread(command.upgrade, cfg, AFTER)

    assert len(await _run(engine, f"SELECT 1 FROM {S}.roles")) == 5  # nothing was changed
