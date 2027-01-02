"""Idempotent seeding: get-or-create by natural keys, never overwrite edited data."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import Building, Department, Floor, IssueCategory, Role, Room, User, UserRole
from app.models.enums import RoleName
from app.models.user import CHAIRMAN_ROLE_ID
from app.seed import initial_data as data

logger = logging.getLogger(__name__)


async def _get_or_create(db: AsyncSession, model, lookup: dict, defaults: dict | None = None):
    instance = await db.scalar(select(model).filter_by(**lookup))
    if instance is not None:
        return instance, False
    instance = model(**lookup, **(defaults or {}))
    db.add(instance)
    await db.flush()
    return instance, True


async def _create_department(db: AsyncSession, seed: data.DepartmentSeed) -> Department:
    dept = Department(name=seed.name, code=seed.code, email_domains=[data.STAFF_EMAIL_DOMAIN])
    db.add(dept)
    await db.flush()
    for building_seed in seed.buildings:
        building = Building(department_id=dept.id, name=building_seed.name)
        db.add(building)
        await db.flush()
        floors = [
            (Floor(building_id=building.id, floor_number=number, name=name), rooms)
            for number, name, rooms in building_seed.floors
        ]
        db.add_all(floor for floor, _ in floors)
        await db.flush()
        db.add_all(
            Room(floor_id=floor.id, room_number=number)
            for floor, rooms in floors
            for number in rooms
        )
    await db.flush()
    return dept


async def seed_organization(db: AsyncSession) -> dict[str, Department]:
    """Create the missing departments with their rooms. Returns all seeded ones by code."""
    codes = [seed.code for seed in data.DEPARTMENTS]
    rows = await db.scalars(select(Department).where(Department.code.in_(codes)))
    departments = {dept.code: dept for dept in rows}
    for seed in data.DEPARTMENTS:
        if seed.code in departments:
            logger.info("department %s exists; leaving its data unchanged", seed.code)
        else:
            departments[seed.code] = await _create_department(db, seed)
    return departments


async def seed_categories(db: AsyncSession) -> None:
    for name, description, is_financial in data.CATEGORIES:
        title, body = data.CATEGORY_TEMPLATES.get(name, (None, None))
        await _get_or_create(
            db,
            IssueCategory,
            {"name": name},
            {
                "description": description,
                "is_financial": is_financial,
                "template_title": title,
                "template_description": body,
            },
        )


async def _ensure_user(
    db: AsyncSession, email: str, name: str, password: str, role: RoleName, dept_id
) -> bool:
    user, created = await _get_or_create(
        db,
        User,
        {"email": email.lower()},
        {"full_name": name, "hashed_password": hash_password(password), "is_active": True},
    )
    if dept_id is not None and await db.scalar(
        select(UserRole.id).where(
            UserRole.user_id == user.id,
            UserRole.department_id.is_not(None),
            UserRole.department_id != dept_id,
        )
    ):
        logger.warning("%s belongs to another department; leaving its roles unchanged", email)
        return created
    role_id = await db.scalar(select(Role.id).where(Role.name == role))
    await _get_or_create(
        db, UserRole, {"user_id": user.id, "role_id": role_id, "department_id": dept_id}
    )
    return created


async def seed_admin(db: AsyncSession, email: str, password: str) -> bool:
    return await _ensure_user(
        db, email, "System Administrator", password, RoleName.SYSTEM_ADMIN, None
    )


async def seed_demo_users(
    db: AsyncSession, departments: dict[str, Department], password: str
) -> int:
    """Two teachers, a maintenance officer, and a chairman for each department without one."""
    created = 0
    teachers_dept = departments[data.DEMO_DEPARTMENT_CODE]
    for email, name in data.DEMO_TEACHERS:
        created += await _ensure_user(db, email, name, password, RoleName.TEACHER, teachers_dept.id)
    email, name = data.DEMO_MAINTENANCE_OFFICER
    created += await _ensure_user(db, email, name, password, RoleName.MAINTENANCE_OFFICER, None)
    chaired = set(
        await db.scalars(select(UserRole.department_id).where(UserRole.role_id == CHAIRMAN_ROLE_ID))
    )
    for code, dept in departments.items():
        if dept.id not in chaired:
            email, name = data.demo_chairman(code)
            created += await _ensure_user(db, email, name, password, RoleName.CHAIRMAN, dept.id)
    return created
