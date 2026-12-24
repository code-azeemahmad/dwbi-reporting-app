"""Departments, buildings, floors, rooms and issue categories (all data-configured)."""

import re
import uuid

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainValidationError, NotFoundError
from app.models import Building, Department, Floor, IssueCategory, Room
from app.schemas.organization import (
    BuildingCreate,
    BuildingUpdate,
    CategoryCreate,
    CategoryUpdate,
    DepartmentCreate,
    DepartmentUpdate,
    FloorCreate,
    FloorUpdate,
    RoomCreate,
    RoomUpdate,
)
from app.services.db_utils import apply_changes, commit_or_conflict


async def get_or_404[T](db: AsyncSession, model: type[T], entity_id: uuid.UUID, label: str) -> T:
    entity = await db.get(model, entity_id)
    if entity is None:
        raise NotFoundError(f"{label} not found")
    return entity


def _active_only(stmt: Select, model: type, include_inactive: bool) -> Select:
    return stmt if include_inactive else stmt.where(model.is_active.is_(True))


# Departments -------------------------------------------------------------------------


async def list_departments(db: AsyncSession, include_inactive: bool) -> list[Department]:
    stmt = _active_only(select(Department), Department, include_inactive)
    return list((await db.scalars(stmt.order_by(Department.name))).all())


async def create_department(db: AsyncSession, data: DepartmentCreate) -> Department:
    dept = Department(**data.model_dump())
    db.add(dept)
    await commit_or_conflict(db, "A department with this name or code already exists")
    return dept


async def update_department(
    db: AsyncSession, dept_id: uuid.UUID, data: DepartmentUpdate
) -> Department:
    dept = await get_or_404(db, Department, dept_id, "Department")
    apply_changes(dept, data)
    await commit_or_conflict(db, "A department with this name or code already exists")
    return dept


# Buildings ---------------------------------------------------------------------------


async def list_buildings(
    db: AsyncSession, department_id: uuid.UUID | None, include_inactive: bool
) -> list[Building]:
    stmt = _active_only(select(Building), Building, include_inactive)
    if department_id:
        stmt = stmt.where(Building.department_id == department_id)
    return list((await db.scalars(stmt.order_by(Building.name))).all())


async def create_building(db: AsyncSession, data: BuildingCreate) -> Building:
    await get_or_404(db, Department, data.department_id, "Department")
    building = Building(**data.model_dump())
    db.add(building)
    await commit_or_conflict(db, "A building with this name already exists in the department")
    return building


async def update_building(
    db: AsyncSession, building_id: uuid.UUID, data: BuildingUpdate
) -> Building:
    building = await get_or_404(db, Building, building_id, "Building")
    apply_changes(building, data)
    await commit_or_conflict(db, "A building with this name already exists in the department")
    return building


# Floors ------------------------------------------------------------------------------


async def list_floors(
    db: AsyncSession, building_id: uuid.UUID | None, include_inactive: bool
) -> list[Floor]:
    stmt = _active_only(select(Floor), Floor, include_inactive)
    if building_id:
        stmt = stmt.where(Floor.building_id == building_id)
    return list((await db.scalars(stmt.order_by(Floor.floor_number))).all())


async def create_floor(db: AsyncSession, data: FloorCreate) -> Floor:
    await get_or_404(db, Building, data.building_id, "Building")
    floor = Floor(**data.model_dump())
    db.add(floor)
    await commit_or_conflict(db, "This floor number already exists in the building")
    return floor


async def update_floor(db: AsyncSession, floor_id: uuid.UUID, data: FloorUpdate) -> Floor:
    floor = await get_or_404(db, Floor, floor_id, "Floor")
    apply_changes(floor, data)
    await commit_or_conflict(db, "This floor number already exists in the building")
    return floor


# Rooms -------------------------------------------------------------------------------


def _natural_key(value: str) -> list[str | int]:
    """Sort key that compares digit runs as numbers, so N2 comes before N10."""
    # The split alternates text and digits, so the same positions always hold the same type.
    parts = re.split(r"(\d+)", value.casefold())
    return [int(part) if i % 2 else part for i, part in enumerate(parts)]


async def list_rooms(
    db: AsyncSession, floor_id: uuid.UUID | None, include_inactive: bool
) -> list[Room]:
    stmt = _active_only(select(Room), Room, include_inactive)
    if floor_id:
        stmt = stmt.where(Room.floor_id == floor_id)
    rooms = (await db.scalars(stmt.order_by(Room.room_number))).all()
    return sorted(rooms, key=lambda room: _natural_key(room.room_number))


async def create_room(db: AsyncSession, data: RoomCreate) -> Room:
    await get_or_404(db, Floor, data.floor_id, "Floor")
    room = Room(**data.model_dump())
    db.add(room)
    await commit_or_conflict(db, "This room number already exists on the floor")
    return room


async def update_room(db: AsyncSession, room_id: uuid.UUID, data: RoomUpdate) -> Room:
    room = await get_or_404(db, Room, room_id, "Room")
    apply_changes(room, data)
    await commit_or_conflict(db, "This room number already exists on the floor")
    return room


# Categories --------------------------------------------------------------------------


async def list_categories(db: AsyncSession, include_inactive: bool) -> list[IssueCategory]:
    stmt = _active_only(select(IssueCategory), IssueCategory, include_inactive)
    return list((await db.scalars(stmt.order_by(IssueCategory.name))).all())


async def create_category(db: AsyncSession, data: CategoryCreate) -> IssueCategory:
    category = IssueCategory(**data.model_dump())
    db.add(category)
    await commit_or_conflict(db, "A category with this name already exists")
    return category


async def update_category(
    db: AsyncSession, category_id: uuid.UUID, data: CategoryUpdate
) -> IssueCategory:
    category = await get_or_404(db, IssueCategory, category_id, "Category")
    apply_changes(category, data)
    await commit_or_conflict(db, "A category with this name already exists")
    return category


# Location validation used by issue reporting -----------------------------------------


async def validate_location(
    db: AsyncSession,
    department_id: uuid.UUID,
    building_id: uuid.UUID | None,
    floor_id: uuid.UUID | None,
    room_id: uuid.UUID | None,
) -> None:
    """Ensure room ⊂ floor ⊂ building ⊂ department, and that every level is active."""
    if room_id and not floor_id:
        raise DomainValidationError("A room requires its floor")
    if floor_id and not building_id:
        raise DomainValidationError("A floor requires its building")
    if building_id:
        building = await db.get(Building, building_id)
        if not building or building.department_id != department_id or not building.is_active:
            raise DomainValidationError("Building does not belong to the selected department")
    if floor_id:
        floor = await db.get(Floor, floor_id)
        if not floor or floor.building_id != building_id or not floor.is_active:
            raise DomainValidationError("Floor does not belong to the selected building")
    if room_id:
        room = await db.get(Room, room_id)
        if not room or room.floor_id != floor_id or not room.is_active:
            raise DomainValidationError("Room does not belong to the selected floor")
