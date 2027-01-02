"""Issue endpoints. Every operation is authorised in the service layer via issue_access."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status

from app.dependencies.auth import CurrentPrincipal, DbSession, SettingsDep, StorageDep
from app.models.enums import IssuePriority, IssueStatus
from app.schemas.common import Page, PageParams
from app.schemas.issue import (
    AssignmentCreate,
    AssignmentUpdate,
    AttachImages,
    CommentCreate,
    CommentOut,
    DocumentOut,
    ImageOut,
    IssueChangeOut,
    IssueCreate,
    IssueDetail,
    IssueListItem,
    IssueUpdate,
    StatusChange,
    StatusHistoryOut,
)
from app.services import (
    assignment_service,
    comment_service,
    document_service,
    image_service,
    issue_service,
)
from app.services.issue_service import SORTS, IssueFilters

router = APIRouter(prefix="/issues", tags=["issues"])


def issue_filters(
    status_: Annotated[list[IssueStatus] | None, Query(alias="status")] = None,
    priority: Annotated[list[IssuePriority] | None, Query()] = None,
    department_id: uuid.UUID | None = None,
    building_id: uuid.UUID | None = None,
    floor_id: uuid.UUID | None = None,
    room_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    reported_by_me: bool = False,
    delayed: bool = False,
    sort: Annotated[str, Query(pattern="^(" + "|".join(SORTS) + ")$")] = "-created_at",
) -> IssueFilters:
    return IssueFilters(
        status=status_,
        priority=priority,
        department_id=department_id,
        building_id=building_id,
        floor_id=floor_id,
        room_id=room_id,
        category_id=category_id,
        q=q,
        reported_by_me=reported_by_me,
        delayed=delayed,
        sort=sort,
    )


@router.post("", response_model=IssueDetail, status_code=status.HTTP_201_CREATED)
async def create_issue(
    body: IssueCreate,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    storage: StorageDep,
):
    return await issue_service.create_issue(db, storage, settings, principal, body)


@router.get("", response_model=Page[IssueListItem])
async def list_issues(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    filters: Annotated[IssueFilters, Depends(issue_filters)],
    params: Annotated[PageParams, Depends()],
):
    return await issue_service.list_issues(db, settings, principal, filters, params)


@router.get("/{issue_id}", response_model=IssueDetail)
async def get_issue(
    issue_id: uuid.UUID, principal: CurrentPrincipal, db: DbSession, settings: SettingsDep
):
    return await issue_service.get_issue_detail(db, settings, principal, issue_id)


@router.patch("/{issue_id}", response_model=IssueDetail)
async def update_issue(
    issue_id: uuid.UUID,
    body: IssueUpdate,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
):
    return await issue_service.update_issue(db, settings, principal, issue_id, body)


@router.patch("/{issue_id}/status", response_model=IssueDetail)
async def change_status(
    issue_id: uuid.UUID,
    body: StatusChange,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
):
    return await issue_service.change_status(db, settings, principal, issue_id, body)


@router.post("/{issue_id}/assignment", response_model=IssueDetail)
async def assign_issue(
    issue_id: uuid.UUID,
    body: AssignmentCreate,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
):
    """Send the issue to a maintenance officer, or move it to another one."""
    return await assignment_service.assign(db, settings, principal, issue_id, body)


@router.patch("/{issue_id}/assignment", response_model=IssueDetail)
async def update_progress(
    issue_id: uuid.UUID,
    body: AssignmentUpdate,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
):
    return await assignment_service.update_progress(db, settings, principal, issue_id, body)


@router.get("/{issue_id}/history", response_model=list[StatusHistoryOut])
async def list_history(issue_id: uuid.UUID, principal: CurrentPrincipal, db: DbSession):
    return await issue_service.list_history(db, principal, issue_id)


@router.get("/{issue_id}/changes", response_model=list[IssueChangeOut])
async def list_changes(issue_id: uuid.UUID, principal: CurrentPrincipal, db: DbSession):
    return await issue_service.list_changes(db, principal, issue_id)


@router.get("/{issue_id}/images", response_model=list[ImageOut])
async def list_images(
    issue_id: uuid.UUID, principal: CurrentPrincipal, db: DbSession, storage: StorageDep
):
    return await image_service.list_images(db, storage, principal, issue_id)


@router.post(
    "/{issue_id}/images", response_model=list[ImageOut], status_code=status.HTTP_201_CREATED
)
async def add_images(
    issue_id: uuid.UUID,
    body: AttachImages,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    storage: StorageDep,
):
    return await image_service.add_images(
        db, storage, settings, principal, issue_id, body.upload_ids
    )


@router.delete("/{issue_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_image(
    issue_id: uuid.UUID,
    image_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    storage: StorageDep,
) -> Response:
    await image_service.delete_image(db, storage, principal, issue_id, image_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{issue_id}/documents", response_model=list[DocumentOut])
async def list_documents(
    issue_id: uuid.UUID, principal: CurrentPrincipal, db: DbSession, storage: StorageDep
):
    return await document_service.list_documents(db, storage, principal, issue_id)


@router.post(
    "/{issue_id}/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED
)
async def add_document(
    issue_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    storage: StorageDep,
    file: UploadFile = File(...),  # noqa: B008
):
    return await document_service.add_document(db, storage, settings, principal, issue_id, file)


@router.delete("/{issue_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    issue_id: uuid.UUID,
    document_id: uuid.UUID,
    principal: CurrentPrincipal,
    db: DbSession,
    storage: StorageDep,
) -> Response:
    await document_service.delete_document(db, storage, principal, issue_id, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{issue_id}/comments", response_model=list[CommentOut])
async def list_comments(issue_id: uuid.UUID, principal: CurrentPrincipal, db: DbSession):
    return await comment_service.list_comments(db, principal, issue_id)


@router.post("/{issue_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
async def add_comment(
    issue_id: uuid.UUID, body: CommentCreate, principal: CurrentPrincipal, db: DbSession
):
    return await comment_service.add_comment(db, principal, issue_id, body)
