"""The real names an assistant may recognise, for one person's part of the university."""

import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.analytics import star_schema as s
from app.assistant.choices import FAMILIAR
from app.assistant.names import Name
from app.assistant.text import words
from app.db.warehouse import Scope, Warehouse
from app.models import Building, Department, Floor, IssueCategory, Room

# The usual kinds of rooms, with other ways to say them. They are known even where there are
# none, so that the answer is "no classrooms" and not the number of all rooms. Any other kind
# is recognised by its own name.
_ROOM_TYPE_WORDS = {
    "Classroom": ("class room",),
    "Lab": ("laboratory",),
    "Lecture Theatre": ("theatre", "theater", "lecture theater", "lecture hall"),
}
# "The first floor" is a place, although a category may list floors among its examples.
_PLACE_WORDS = {"floor", "room", "classroom", "lab", "hall", "building"}
PRIORITY_NAMES = tuple(
    Name("priority", level, level, also=(f"{level} priority", f"priority {level}", *extra))
    for level, extra in (
        ("low", ()),
        ("medium", ()),
        ("high", ()),
        ("critical", ("critical", "urgent")),
    )
)


async def department_names(db: AsyncSession) -> list[Name]:
    rows = await db.execute(select(Department.id, Department.name, Department.code))
    return [Name("department", str(i), name, code=code) for i, name, code in rows.all()]


def examples(description: str | None) -> tuple[str, ...]:
    """What a category's description lists: "Desks, chairs and cabinets". Sentences do not count."""
    items = re.split(r",|\band\b|\bor\b", description or "")
    short = (i.strip() for i in items if len(i.split()) in (1, 2))
    return tuple(i for i in short if not set(words(i)) <= FAMILIAR | _PLACE_WORDS)


async def category_names(db: AsyncSession) -> list[Name]:
    rows = await db.execute(select(IssueCategory.id, IssueCategory.name, IssueCategory.description))
    return [Name("category", str(i), name, also=examples(about)) for i, name, about in rows.all()]


async def place_names(db: AsyncSession, departments: frozenset[uuid.UUID] | None) -> list[Name]:
    """Buildings and rooms, of some departments or (None) of all."""
    scope = [] if departments is None else [Building.department_id.in_(departments)]
    buildings = await db.execute(
        select(Building.id, Building.name, Building.department_id).where(*scope)
    )
    rooms = await db.execute(
        select(Room.id, Room.room_number, Room.room_name, Building.id, Building.department_id)
        .join(Floor, Floor.id == Room.floor_id)
        .join(Building, Building.id == Floor.building_id)
        .where(*scope)
    )
    return [
        *(Name("building", str(i), name, department=str(d)) for i, name, d in buildings.all()),
        *(
            Name(
                "room",
                str(i),
                number,
                parent=str(building),
                department=str(d),
                also=(name,) if name else (),
            )
            for i, number, name, building, d in rooms.all()
        ),
    ]


async def room_type_names(warehouse: Warehouse, scope: Scope) -> list[Name]:
    """Kinds of rooms are known only to the warehouse, from the room register."""
    column = s.room_now.c.room_type

    async def work(conn: AsyncConnection) -> list[str]:
        found = await conn.scalars(
            select(column)
            .where(s.room_now.c.is_current, s.room_now.c.is_active, column.is_not(None))
            .distinct()
            .order_by(column)
        )
        return list(found)

    present = await warehouse.run(scope, work)
    kinds = [*present, *(kind for kind in _ROOM_TYPE_WORDS if kind not in present)]
    return [Name("room_type", kind, kind, also=_ROOM_TYPE_WORDS.get(kind, ())) for kind in kinds]


async def rooms_of_type(warehouse: Warehouse, scope: Scope, kind: str) -> list[uuid.UUID]:
    """For lists of live issues: the application itself does not know kinds of rooms."""

    async def work(conn: AsyncConnection) -> list[str]:
        c = s.room_now.c
        query = select(c.room_id).where(c.is_current, c.room_type == kind, c.room_id.is_not(None))
        return list(await conn.scalars(query))

    return [uuid.UUID(str(i)) for i in await warehouse.run(scope, work)]
