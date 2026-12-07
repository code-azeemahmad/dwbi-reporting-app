"""Organization configuration. Reads: any authenticated user. Writes: system administrators."""

import uuid

from fastapi import APIRouter, status

from app.core.permissions import Principal
from app.dependencies.auth import AdminPrincipal, CurrentPrincipal, DbSession
from app.schemas.organization import (
    BuildingCreate,
    BuildingOut,
    BuildingUpdate,
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    FloorCreate,
    FloorOut,
    FloorUpdate,
    RoomCreate,
    RoomOut,
    RoomUpdate,
)
from app.services import organization_service as svc

router = APIRouter(tags=["organization"])


def _include_inactive(principal: Principal, requested: bool) -> bool:
    # Only administrators may see deactivated configuration.
    return requested and principal.is_admin


@router.get("/departments", response_model=list[DepartmentOut])
async def list_departments(
    principal: CurrentPrincipal, db: DbSession, include_inactive: bool = False
):
    return await svc.list_departments(db, _include_inactive(principal, include_inactive))


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
async def create_department(body: DepartmentCreate, _: AdminPrincipal, db: DbSession):
    return await svc.create_department(db, body)


@router.patch("/departments/{department_id}", response_model=DepartmentOut)
async def update_department(
    department_id: uuid.UUID, body: DepartmentUpdate, _: AdminPrincipal, db: DbSession
):
    return await svc.update_department(db, department_id, body)


@router.get("/buildings", response_model=list[BuildingOut])
async def list_buildings(
    principal: CurrentPrincipal,
    db: DbSession,
    department_id: uuid.UUID | None = None,
    include_inactive: bool = False,
):
    return await svc.list_buildings(
        db, department_id, _include_inactive(principal, include_inactive)
    )


@router.post("/buildings", response_model=BuildingOut, status_code=status.HTTP_201_CREATED)
async def create_building(body: BuildingCreate, _: AdminPrincipal, db: DbSession):
    return await svc.create_building(db, body)


@router.patch("/buildings/{building_id}", response_model=BuildingOut)
async def update_building(
    building_id: uuid.UUID, body: BuildingUpdate, _: AdminPrincipal, db: DbSession
):
    return await svc.update_building(db, building_id, body)


@router.get("/floors", response_model=list[FloorOut])
async def list_floors(
    principal: CurrentPrincipal,
    db: DbSession,
    building_id: uuid.UUID | None = None,
    include_inactive: bool = False,
):
    return await svc.list_floors(db, building_id, _include_inactive(principal, include_inactive))


@router.post("/floors", response_model=FloorOut, status_code=status.HTTP_201_CREATED)
async def create_floor(body: FloorCreate, _: AdminPrincipal, db: DbSession):
    return await svc.create_floor(db, body)


@router.patch("/floors/{floor_id}", response_model=FloorOut)
async def update_floor(floor_id: uuid.UUID, body: FloorUpdate, _: AdminPrincipal, db: DbSession):
    return await svc.update_floor(db, floor_id, body)


@router.get("/rooms", response_model=list[RoomOut])
async def list_rooms(
    principal: CurrentPrincipal,
    db: DbSession,
    floor_id: uuid.UUID | None = None,
    include_inactive: bool = False,
):
    return await svc.list_rooms(db, floor_id, _include_inactive(principal, include_inactive))


@router.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
async def create_room(body: RoomCreate, _: AdminPrincipal, db: DbSession):
    return await svc.create_room(db, body)


@router.patch("/rooms/{room_id}", response_model=RoomOut)
async def update_room(room_id: uuid.UUID, body: RoomUpdate, _: AdminPrincipal, db: DbSession):
    return await svc.update_room(db, room_id, body)


@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(
    principal: CurrentPrincipal, db: DbSession, include_inactive: bool = False
):
    return await svc.list_categories(db, _include_inactive(principal, include_inactive))


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def create_category(body: CategoryCreate, _: AdminPrincipal, db: DbSession):
    return await svc.create_category(db, body)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: uuid.UUID, body: CategoryUpdate, _: AdminPrincipal, db: DbSession
):
    return await svc.update_category(db, category_id, body)
