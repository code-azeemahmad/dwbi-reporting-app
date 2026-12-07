import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.dependencies.auth import CurrentPrincipal, DbSession
from app.schemas.common import Page, PageParams
from app.schemas.notification import NotificationOut, UnreadCount
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=Page[NotificationOut])
async def list_notifications(
    principal: CurrentPrincipal,
    db: DbSession,
    params: Annotated[PageParams, Depends()],
    unread_only: bool = False,
):
    return await notification_service.list_notifications(db, principal.id, params, unread_only)


@router.get("/unread-count", response_model=UnreadCount)
async def unread_count(principal: CurrentPrincipal, db: DbSession):
    return UnreadCount(unread=await notification_service.unread_count(db, principal.id))


@router.patch("/read-all", status_code=status.HTTP_204_NO_CONTENT)
async def mark_all_read(principal: CurrentPrincipal, db: DbSession) -> Response:
    await notification_service.mark_all_read(db, principal.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(
    notification_id: uuid.UUID, principal: CurrentPrincipal, db: DbSession
) -> Response:
    await notification_service.mark_read(db, principal.id, notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
