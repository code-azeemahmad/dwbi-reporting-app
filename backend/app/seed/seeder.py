"""Idempotent seeding: get-or-create by natural keys, never overwrite edited data."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import Building, Department, Floor, IssueCategory, Role, Room, User, UserRole
from app.models.enums import RoleName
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


async def seed_organization(db: AsyncSession) -> Department:
    dept, created = await _get_or_create(
        db,
        Department,
        {"code": data.DEPARTMENT["code"]},
        {
            "name": data.DEPARTMENT["name"],
            "description": data.DEPARTMENT["description"],
            "email_domains": data.DEPARTMENT["email_domains"],
        },
    )
    if not created:
        logger.info("department %s exists; leaving organization data unchanged", dept.code)
        return dept
    building, _ = await _get_or_create(
        db, Building, {"department_id": dept.id, "name": data.BUILDING["name"]}
    )
    for number, name, rooms in data.FLOORS:
        floor, _ = await _get_or_create(
            db, Floor, {"building_id": building.id, "floor_number": number}, {"name": name}
        )
        for room_number in rooms:
            await _get_or_create(db, Room, {"floor_id": floor.id, "room_number": room_number})
    return dept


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
    role_id = await db.scalar(select(Role.id).where(Role.name == role))
    await _get_or_create(
        db, UserRole, {"user_id": user.id, "role_id": role_id, "department_id": dept_id}
    )
    return created


async def seed_admin(db: AsyncSession, email: str, password: str) -> bool:
    return await _ensure_user(
        db, email, "System Administrator", password, RoleName.SYSTEM_ADMIN, None
    )


async def seed_demo_users(db: AsyncSession, dept: Department, password: str) -> int:
    created = 0
    for email, name, role in data.DEMO_USERS:
        created += await _ensure_user(db, email, name, password, RoleName(role), dept.id)
    return created
