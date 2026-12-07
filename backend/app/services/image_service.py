"""Issue images: authorised listing with short-lived URLs, adding and removing."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import NotFoundError, PermissionDeniedError
from app.core.permissions import Principal
from app.models import IssueImage, User
from app.models.enums import IssueStatus
from app.schemas.issue import ImageOut, PersonRef
from app.services import upload_service
from app.services.issue_access import load_issue_for
from app.services.signed_urls import SignedObject
from app.services.storage import ObjectStorage


async def list_images(
    db: AsyncSession, storage: ObjectStorage, principal: Principal, issue_id: uuid.UUID
) -> list[ImageOut]:
    # Authorise issue access before issuing any object URL.
    await load_issue_for(db, principal, issue_id)
    rows = await db.execute(
        select(IssueImage, User)
        .join(User, User.id == IssueImage.uploaded_by)
        .where(IssueImage.issue_id == issue_id)
        .order_by(IssueImage.created_at.asc(), IssueImage.id)
    )
    pairs = rows.all()
    # One batched signing request, not one per image.
    urls = await storage.signed_urls(
        [SignedObject(key=img.object_key, content_type=img.content_type) for img, _ in pairs]
    )
    return [
        ImageOut(
            id=img.id,
            original_filename=img.original_filename,
            content_type=img.content_type,
            file_size=img.file_size,
            uploaded_by=PersonRef.model_validate(user),
            created_at=img.created_at,
            url=url,
        )
        for (img, user), url in zip(pairs, urls, strict=True)
    ]


async def add_images(
    db: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    principal: Principal,
    issue_id: uuid.UUID,
    upload_ids: list[uuid.UUID],
) -> list[ImageOut]:
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    if not access.can_add_images:
        raise PermissionDeniedError("You cannot add images to this issue")
    await upload_service.attach_uploads(
        db, storage, principal, issue_id, upload_ids, settings.upload_max_images_per_issue
    )
    await db.commit()
    return await list_images(db, storage, principal, issue_id)


async def delete_image(
    db: AsyncSession,
    storage: ObjectStorage,
    principal: Principal,
    issue_id: uuid.UUID,
    image_id: uuid.UUID,
) -> None:
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    image = await db.scalar(
        select(IssueImage).where(IssueImage.id == image_id, IssueImage.issue_id == issue_id)
    )
    if image is None:
        raise NotFoundError("Image not found")
    own_early_image = (
        image.uploaded_by == principal.id
        and access.is_reporter
        and access.status == IssueStatus.SUBMITTED
    )
    if not (own_early_image or access.can_manage):
        raise PermissionDeniedError("You cannot remove this image")
    key = image.object_key
    await db.delete(image)
    await db.commit()
    await storage.delete(key)
