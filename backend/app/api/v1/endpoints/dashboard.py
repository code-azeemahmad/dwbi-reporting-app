import uuid

from fastapi import APIRouter

from app.dependencies.auth import CurrentPrincipal, DbSession, SettingsDep
from app.schemas.dashboard import (
    AdminDashboard,
    ChairmanDashboard,
    MaintenanceDashboard,
    ManagementDashboard,
    TeacherDashboard,
)
from app.services import dashboard_service as svc

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/teacher", response_model=TeacherDashboard)
async def teacher(principal: CurrentPrincipal, db: DbSession, settings: SettingsDep):
    return await svc.teacher_dashboard(db, settings, principal)


@router.get("/management", response_model=ManagementDashboard)
async def management(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    department_id: uuid.UUID | None = None,
):
    return await svc.management_dashboard(db, settings, principal, department_id)


@router.get("/chairman", response_model=ChairmanDashboard)
async def chairman(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    department_id: uuid.UUID | None = None,
):
    return await svc.chairman_dashboard(db, settings, principal, department_id)


@router.get("/maintenance", response_model=MaintenanceDashboard)
async def maintenance(principal: CurrentPrincipal, db: DbSession, settings: SettingsDep):
    return await svc.maintenance_dashboard(db, settings, principal)


@router.get("/admin", response_model=AdminDashboard)
async def admin(principal: CurrentPrincipal, db: DbSession):
    return await svc.admin_dashboard(db, principal)
