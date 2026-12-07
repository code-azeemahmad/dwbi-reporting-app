"""Test data builders. Organization data is created explicitly per test (never hardcoded)."""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import Building, Department, Floor, IssueCategory, Role, Room, User, UserRole
from app.models.enums import RoleName

DEFAULT_PASSWORD = "correct-horse-battery-staple"  # noqa: S105
_PASSWORD_HASH = hash_password(DEFAULT_PASSWORD)


@dataclass
class Location:
    department: Department
    building: Building
    floor: Floor
    room: Room


def _suffix() -> str:
    return uuid.uuid4().hex[:6].upper()


async def make_location(db: AsyncSession, code: str | None = None) -> Location:
    code = code or f"D{_suffix()}"
    dept = Department(name=f"Department {code}", code=code)
    db.add(dept)
    await db.flush()
    building = Building(department_id=dept.id, name="Building A")
    db.add(building)
    await db.flush()
    floor = Floor(building_id=building.id, name="Ground", floor_number=0)
    db.add(floor)
    await db.flush()
    room = Room(floor_id=floor.id, room_number="101")
    db.add(room)
    await db.commit()
    return Location(dept, building, floor, room)


async def make_category(
    db: AsyncSession, name: str | None = None, *, is_financial: bool = False
) -> IssueCategory:
    category = IssueCategory(name=name or f"Category {_suffix()}", is_financial=is_financial)
    db.add(category)
    await db.commit()
    return category


async def make_user(
    db: AsyncSession,
    *grants: tuple[RoleName, uuid.UUID | None],
    email: str | None = None,
    is_active: bool = True,
) -> User:
    user = User(
        full_name=f"User {_suffix()}",
        email=email or f"user-{uuid.uuid4().hex[:10]}@example.edu",
        hashed_password=_PASSWORD_HASH,
        is_active=is_active,
    )
    db.add(user)
    await db.flush()
    rows = await db.execute(select(Role.name, Role.id))
    role_ids = {name: rid for name, rid in rows.all()}
    for role, dept_id in grants:
        db.add(UserRole(user_id=user.id, role_id=role_ids[role.value], department_id=dept_id))
    await db.commit()
    return user
