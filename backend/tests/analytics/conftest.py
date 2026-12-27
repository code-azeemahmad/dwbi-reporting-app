"""A small warehouse with figures that can be checked by hand."""

import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import RoleName
from tests.analytics.helpers import AS_OF, World
from tests.conftest import LoginAs, running_app
from tests.factories import make_user
from tests.issue_helpers import make_dept
from tests.warehouse import WarehouseBuilder, create_warehouse


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def warehouse_urls(test_database_url: str) -> tuple[str, str]:
    name = f"{make_url(test_database_url).database}_warehouse"
    return await create_warehouse(test_database_url, name)


@pytest.fixture
async def app(
    test_database_url: str, warehouse_urls: tuple[str, str], tmp_path: Path
) -> AsyncIterator[FastAPI]:
    async with running_app(
        test_database_url, tmp_path, warehouse_database_url=warehouse_urls[0]
    ) as application:
        yield application


@pytest.fixture
async def builder(warehouse_urls: tuple[str, str]) -> AsyncIterator[WarehouseBuilder]:
    conn = await asyncpg.connect(warehouse_urls[1])
    build = WarehouseBuilder(conn, AS_OF)
    await build.clear()
    yield build
    await conn.close()


@pytest.fixture
async def world(db: AsyncSession, login_as: LoginAs, builder: WarehouseBuilder) -> World:
    """Department A: 5 issues in 2 rooms (one without a room). Department B: 1 issue."""
    a, b = await make_dept(db), await make_dept(db)
    dept_a, dept_b = a.loc.department.id, b.loc.department.id
    plumbing, wiring = str(uuid.uuid4()), str(uuid.uuid4())
    await builder.refresh()
    await builder.department(dept_a, "AAA", "Department A")
    await builder.department(dept_b, "BBB", "Department B")
    pipes, wires = (
        await builder.category(plumbing, "Plumbing"),
        await builder.category(wiring, "Wiring"),
    )
    lab_id = uuid.uuid4()
    # The lab was a classroom when its issue was reported (a type 2 change).
    old_lab = await builder.room(lab_id, dept_a, "Main", "Lab 1", current=False)
    await builder.room(lab_id, dept_a, "Main", "Lab 1", room_type="Lab")
    r101 = await builder.room(uuid.uuid4(), dept_a, "Main", "101")
    b1 = await builder.room(uuid.uuid4(), dept_b, "Annex", "B1")

    done = await builder.issue(
        dept_a, r101, pipes, reported_days_ago=40, status="closed", resolved_after=4
    )
    await builder.issue(
        dept_a,
        r101,
        pipes,
        reported_days_ago=30,
        status="resolved",
        resolved_after=10,
        priority="high",
        reopened=1,
    )
    await builder.issue(dept_a, r101, wires, reported_days_ago=10, priority="critical")
    await builder.issue(dept_a, old_lab, wires, reported_days_ago=2)
    await builder.issue(dept_a, -1, wires, reported_days_ago=60, status="rejected")
    other = await builder.issue(
        dept_b, b1, pipes, reported_days_ago=20, status="resolved", resolved_after=2
    )
    fixer, electric = await builder.vendor("Fixer"), await builder.vendor("Electric")
    await builder.work_order(
        done, dept_a, r101, pipes, fixer, started_days_ago=38, labour=100, material=50
    )
    await builder.work_order(
        other, dept_b, b1, pipes, electric, started_days_ago=19, labour=900, material=100
    )
    return World(
        a=a,
        b=b,
        chairman=await login_as(a.chairman),
        admin=await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None))),
        plumbing=plumbing,
        wiring=wiring,
    )
