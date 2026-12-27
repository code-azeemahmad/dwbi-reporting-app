"""User administration endpoints (system administrators)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.dependencies.auth import AdminPrincipal, DbSession
from app.models.enums import RoleName
from app.schemas.common import Page, PageParams
from app.schemas.user import UserCreate, UserOut, UserStatusUpdate, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserOut])
async def list_users(
    _: AdminPrincipal,
    db: DbSession,
    params: Annotated[PageParams, Depends()],
    q: Annotated[str | None, Query(max_length=100)] = None,
    role: RoleName | None = None,
    department_id: uuid.UUID | None = None,
):
    return await user_service.list_users(db, params, q, role, department_id)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(body: UserCreate, _: AdminPrincipal, db: DbSession):
    return await user_service.create_user(db, body)


@router.get("/{user_id}", response_model=UserOut)
async def get_user(user_id: uuid.UUID, _: AdminPrincipal, db: DbSession):
    return await user_service.get_user(db, user_id)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(user_id: uuid.UUID, body: UserUpdate, actor: AdminPrincipal, db: DbSession):
    return await user_service.update_user(db, actor, user_id, body)


@router.patch("/{user_id}/status", response_model=UserOut)
async def set_user_status(
    user_id: uuid.UUID, body: UserStatusUpdate, actor: AdminPrincipal, db: DbSession
):
    return await user_service.set_user_status(db, actor, user_id, body.is_active)
