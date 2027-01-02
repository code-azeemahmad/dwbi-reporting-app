"""The central maintenance office."""

from fastapi import APIRouter

from app.dependencies.auth import CurrentPrincipal, DbSession
from app.schemas.maintenance import OfficerOut
from app.services import assignment_service

router = APIRouter(prefix="/maintenance", tags=["maintenance"])


@router.get("/officers", response_model=list[OfficerOut])
async def list_officers(principal: CurrentPrincipal, db: DbSession):
    return await assignment_service.list_officers(db, principal)
