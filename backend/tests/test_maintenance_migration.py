# ruff: noqa: S608 - the only interpolated value is the constant schema name
"""Adding the maintenance officer to a database, and taking it away again (ADR-024)."""

import asyncio
import os
import uuid

import pytest
from alembic.config import Config
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import command
from tests.conftest import BACKEND_ROOT, _ensure_database, _reset_schema

BEFORE = "e81f4c6a2d95"
AFTER = "f2b7c5d81e34"
S = "dwbi_project"


@pytest.fixture
async def upgraded(test_database_url: str):
    base = make_url(os.environ["TEST_DATABASE_URL"])
    url = base.set(database=f"{base.database}_officer").render_as_string(hide_password=False)
    await _ensure_database(url)
    await _reset_schema(url)
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    await asyncio.to_thread(command.upgrade, cfg, AFTER)
    engine = create_async_engine(url)
    yield engine, cfg
    await engine.dispose()


async def test_downgrade_keeps_issues_usable_and_notes_private(upgraded) -> None:
    engine, cfg = upgraded

    async def run(sql: str, **params):
        async with engine.begin() as conn:
            result = await conn.execute(text(sql), params)
            return result.all() if result.returns_rows else None

    protected = await run("SELECT relrowsecurity FROM pg_class WHERE relname = 'issue_assignments'")
    assert protected == [(True,)]

    dept, category, issue, chairman, officer = (uuid.uuid4() for _ in range(5))
    await run(f"INSERT INTO {S}.departments (id, name, code) VALUES (:i, 'D', 'D')", i=dept)
    await run(f"INSERT INTO {S}.issue_categories (id, name) VALUES (:i, 'Lights')", i=category)
    people = ((chairman, "chairman", dept), (officer, "maintenance_officer", None))
    for person, role, department in people:
        await run(
            f"INSERT INTO {S}.users (id, full_name, email, hashed_password) "
            "VALUES (:i, 'x', :e, 'x')",
            i=person,
            e=f"{role}@example.edu",
        )
        await run(
            f"INSERT INTO {S}.user_roles (id, user_id, role_id, department_id) "
            f"SELECT gen_random_uuid(), :u, id, :d FROM {S}.roles WHERE name = :r",
            u=person,
            d=department,
            r=role,
        )
    await run(
        f"INSERT INTO {S}.issues (id, issue_number, department_id, category_id, created_by, "
        "title, description, priority, status) "
        "VALUES (:i, 'D-1', :d, :c, :u, 't', 'd', 'low', 'assigned')",
        i=issue,
        d=dept,
        c=category,
        u=chairman,
    )
    await run(
        f"INSERT INTO {S}.issue_assignments (id, issue_id, officer_id, assigned_by) "
        "VALUES (gen_random_uuid(), :i, :o, :c)",
        i=issue,
        o=officer,
        c=chairman,
    )
    await run(
        f"INSERT INTO {S}.issue_comments (id, issue_id, user_id, content, visibility) "
        "VALUES (gen_random_uuid(), :i, :o, 'Parts ordered', 'maintenance')",
        i=issue,
        o=officer,
    )
    await run(
        f"INSERT INTO {S}.issue_changes (id, issue_id, changed_by, field, old_value, new_value) "
        "VALUES (gen_random_uuid(), :i, :o, 'workers', '2', '3')",
        i=issue,
        o=officer,
    )

    await asyncio.to_thread(command.downgrade, cfg, BEFORE)

    assert await run(f"SELECT status FROM {S}.issues") == [("approved",)]
    assert await run(f"SELECT changed_by, new_status FROM {S}.issue_status_history") == [
        (chairman, "approved")
    ]
    # Never turned into something the reporter can read.
    assert await run(f"SELECT visibility FROM {S}.issue_comments") == [("internal",)]
    assert await run(f"SELECT 1 FROM {S}.issue_changes") == []
    active = await run(f"SELECT id, is_active FROM {S}.users")
    assert dict(map(tuple, active)) == {chairman: True, officer: False}

    await asyncio.to_thread(command.upgrade, cfg, AFTER)  # and it can be added again
    roles = await run(f"SELECT name FROM {S}.roles ORDER BY name")
    assert [r[0] for r in roles] == ["chairman", "maintenance_officer", "system_admin", "teacher"]
