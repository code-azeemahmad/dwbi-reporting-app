"""User administration (system administrators) and staff lookups."""

import uuid
from collections import defaultdict

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainValidationError, NotFoundError, PermissionDeniedError
from app.core.permissions import Principal
from app.core.security import hash_password
from app.models import Department, Role, User, UserRole
from app.models.enums import RoleName
from app.schemas.auth import RoleGrantOut
from app.schemas.common import Page, PageParams
from app.schemas.user import RoleGrantIn, UserCreate, UserOut, UserSummary, UserUpdate
from app.services import auth_service
from app.services.db_utils import commit_or_conflict, flush_or_conflict

DUPLICATE_EMAIL = "A user with this email already exists"


async def _grants_for(db: AsyncSession, user_ids: list[uuid.UUID]) -> dict:
    grants: dict[uuid.UUID, list[RoleGrantOut]] = defaultdict(list)
    if not user_ids:
        return grants
    rows = await db.execute(
        select(UserRole.user_id, Role.name, UserRole.department_id, Department.name)
        .join(Role, Role.id == UserRole.role_id)
        .outerjoin(Department, Department.id == UserRole.department_id)
        .where(UserRole.user_id.in_(user_ids))
        .order_by(Role.name)
    )
    for user_id, role, dept_id, dept_name in rows.all():
        grants[user_id].append(
            RoleGrantOut(role=RoleName(role), department_id=dept_id, department_name=dept_name)
        )
    return grants


def _to_out(user: User, grants: list[RoleGrantOut]) -> UserOut:
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        is_active=user.is_active,
        created_at=user.created_at,
        roles=grants,
    )


async def list_users(
    db: AsyncSession,
    params: PageParams,
    q: str | None,
    role: RoleName | None,
    department_id: uuid.UUID | None,
) -> Page[UserOut]:
    stmt = select(User)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.full_name.ilike(like), User.email.ilike(like)))
    if role or department_id:
        sub = select(UserRole.user_id).join(Role, Role.id == UserRole.role_id)
        if role:
            sub = sub.where(Role.name == role)
        if department_id:
            sub = sub.where(UserRole.department_id == department_id)
        stmt = stmt.where(User.id.in_(sub))
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    users = (
        await db.scalars(
            stmt.order_by(User.full_name).offset(params.offset).limit(params.page_size)
        )
    ).all()
    grants = await _grants_for(db, [u.id for u in users])
    return Page(
        items=[_to_out(u, grants[u.id]) for u in users],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> UserOut:
    user = await db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found")
    grants = await _grants_for(db, [user.id])
    return _to_out(user, grants[user.id])


async def _replace_roles(db: AsyncSession, user_id: uuid.UUID, roles: list[RoleGrantIn]) -> None:
    role_ids = {name: rid for name, rid in (await db.execute(select(Role.name, Role.id))).all()}
    dept_ids = {r.department_id for r in roles if r.department_id}
    if dept_ids:
        found = set(
            (await db.scalars(select(Department.id).where(Department.id.in_(dept_ids)))).all()
        )
        if found != dept_ids:
            raise DomainValidationError("One or more departments do not exist")
    existing = (await db.scalars(select(UserRole).where(UserRole.user_id == user_id))).all()
    for row in existing:
        await db.delete(row)
    await db.flush()
    unique = {(r.role, r.department_id) for r in roles}
    for role, dept in unique:
        db.add(UserRole(user_id=user_id, role_id=role_ids[role.value], department_id=dept))


async def create_user(db: AsyncSession, data: UserCreate) -> UserOut:
    user = User(
        full_name=data.full_name,
        email=auth_service.normalize_email(data.email),
        hashed_password=hash_password(data.password),
        is_active=True,
    )
    db.add(user)
    await flush_or_conflict(db, DUPLICATE_EMAIL)
    await _replace_roles(db, user.id, data.roles)
    await commit_or_conflict(db, DUPLICATE_EMAIL)
    return await get_user(db, user.id)


async def update_user(
    db: AsyncSession, actor: Principal, user_id: uuid.UUID, data: UserUpdate
) -> UserOut:
    user = await db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found")
    if data.full_name is not None:
        user.full_name = data.full_name
    if data.email is not None:
        user.email = auth_service.normalize_email(data.email)
    if data.password is not None:
        user.hashed_password = hash_password(data.password)
        await auth_service.revoke_all_sessions(db, user.id)
    if data.roles is not None:
        if user.id == actor.id and not any(r.role == RoleName.SYSTEM_ADMIN for r in data.roles):
            raise PermissionDeniedError("You cannot remove your own administrator role")
        await _replace_roles(db, user.id, data.roles)
    await commit_or_conflict(db, DUPLICATE_EMAIL)
    return await get_user(db, user.id)


async def set_user_status(
    db: AsyncSession, actor: Principal, user_id: uuid.UUID, is_active: bool
) -> UserOut:
    user = await db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found")
    if user.id == actor.id and not is_active:
        raise PermissionDeniedError("You cannot deactivate your own account")
    user.is_active = is_active
    if not is_active:
        await auth_service.revoke_all_sessions(db, user.id)
    await db.commit()
    return await get_user(db, user.id)


async def list_maintenance_staff(
    db: AsyncSession, principal: Principal, department_id: uuid.UUID
) -> list[UserSummary]:
    if not (principal.is_manager_of(department_id) or principal.is_admin):
        raise PermissionDeniedError("Not permitted for this department")
    stmt = (
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(
            Role.name == RoleName.MAINTENANCE_STAFF,
            UserRole.department_id == department_id,
            User.is_active.is_(True),
        )
        .order_by(User.full_name)
    )
    users = (await db.scalars(stmt)).all()
    return [UserSummary.model_validate(u) for u in users]
