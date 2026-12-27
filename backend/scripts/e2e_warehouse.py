"""Create the warehouse for the browser E2E (used by scripts/e2e.sh); prints its URL.

Fills it with made-up issues for the demo department and for one that exists only here, so
a test can prove that a chairman never sees the other. Runs only against the local *_e2e
database (tests/warehouse.py refuses any other server).
"""

import asyncio
import os
import random
import sys
import uuid
from datetime import UTC, datetime

import asyncpg
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.db.base import DB_SCHEMA
from tests.warehouse import WarehouseBuilder, create_warehouse

AS_OF = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
OTHER_DEPARTMENT = "Astronomy Department"
OTHER_BUILDING = "Observatory"
ISSUES_PER_DEPARTMENT = 90
HISTORY_DAYS = 420
PRIORITIES = ("low", "medium", "medium", "high", "critical")


async def _organisation(url: str) -> tuple[list, list, list]:
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            await conn.execute(text(f'SET search_path TO "{DB_SCHEMA}"'))
            departments = (await conn.execute(text("SELECT id, code, name FROM departments"))).all()
            rooms = (
                await conn.execute(
                    text(
                        "SELECT r.id, b.department_id, b.name, r.room_number FROM rooms r"
                        " JOIN floors f ON f.id = r.floor_id"
                        " JOIN buildings b ON b.id = f.building_id"
                        " ORDER BY b.name, r.room_number"
                    )
                )
            ).all()
            categories = (
                await conn.execute(text("SELECT id, name FROM issue_categories ORDER BY name"))
            ).all()
    finally:
        await engine.dispose()
    return departments, rooms, categories


async def _fill(build: WarehouseBuilder, department_id, rooms, categories, vendors, rng) -> None:
    for _ in range(ISSUES_PER_DEPARTMENT):
        ago = rng.randrange(1, HISTORY_DAYS)
        room, category = rng.choice(rooms), rng.choice(categories)
        fixed = ago > 14 or rng.random() < 0.3
        number = await build.issue(
            department_id,
            room,
            category,
            reported_days_ago=ago,
            status="closed" if fixed else "submitted",
            priority=rng.choice(PRIORITIES),
            resolved_after=min(ago, rng.randrange(1, 14)) if fixed else None,
            reopened=int(fixed and rng.random() < 0.1),
        )
        if fixed:
            await build.work_order(
                number,
                department_id,
                room,
                category,
                rng.choice(vendors),
                started_days_ago=ago,
                labour=rng.randrange(1, 9) * 1000,
                material=rng.randrange(1, 9) * 1500,
            )


async def main(url: str) -> str:
    database = make_url(url).database or ""
    if not database.endswith("_e2e"):
        sys.exit("refusing: DATABASE_URL must name the local *_e2e database")
    departments, rooms, categories = await _organisation(url)
    reader_url, owner_dsn = await create_warehouse(url, f"{database}_warehouse")
    conn = await asyncpg.connect(owner_dsn)
    build, rng = WarehouseBuilder(conn, AS_OF), random.Random(13)  # noqa: S311
    try:
        await build.refresh()
        category_keys = [await build.category(c.id, c.name) for c in categories]
        vendors = [await build.vendor(name) for name in ("Works Department", "City Repairs")]
        for d in departments:
            await build.department(d.id, d.code, d.name)
            own = [
                await build.room(r.id, d.id, r.name, r.room_number)
                for r in rooms
                if r.department_id == d.id
            ]
            if own:
                await _fill(build, d.id, own, category_keys, vendors, rng)
        other = uuid.uuid4()
        await build.department(other, "AST", OTHER_DEPARTMENT)
        dome = await build.room(uuid.uuid4(), other, OTHER_BUILDING, "Dome 1", room_type="Lab")
        await _fill(build, other, [dome], category_keys, vendors, rng)
        await build.pipeline_run("20261220T120000Z", "succeeded")
    finally:
        await conn.close()
    return reader_url


if __name__ == "__main__":
    print(asyncio.run(main(os.environ["DATABASE_URL"])))
