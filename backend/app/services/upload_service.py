"""Photo and video uploads: validation, pending files, attaching to issues (ADR-P001, ADR-016)."""

import logging
import re
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ConflictError, DomainValidationError, NotFoundError
from app.core.permissions import Principal
from app.models import IssueDocument, IssueImage, Upload, User
from app.schemas.issue import UploadOut
from app.services.signed_urls import SignedObject
from app.services.storage import ObjectStorage, require_url

logger = logging.getLogger(__name__)

READ_CHUNK = 64 * 1024
IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
# Recorded by the in-app camera: MP4 on iPhones and newer Chrome, WebM elsewhere (ADR-016).
VIDEO_TYPES = {"video/mp4": "mp4", "video/webm": "webm"}
ALLOWED_TYPES = IMAGE_TYPES | VIDEO_TYPES
# HEIC and AVIF photos are "ftyp" files too, so only these brands count as MP4 video.
MP4_BRANDS = frozenset({b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1"})
SIGNATURE_BYTES = 64
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]+")


def _is_webm(head: bytes) -> bool:
    """An EBML file whose DocType element (0x4282) says "webm", not general Matroska."""
    if not head.startswith(b"\x1a\x45\xdf\xa3"):
        return False
    _, found, doc_type = head.partition(b"\x42\x82\x84")
    return bool(found) and doc_type.startswith(b"webm")


def detect_media_type(data: bytes) -> str | None:
    """Identify an allowed photo or video from its signature (never trust the declared type)."""
    head = data[:SIGNATURE_BYTES]
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[4:8] == b"ftyp" and head[8:12] in MP4_BRANDS:
        return "video/mp4"
    if _is_webm(head):
        return "video/webm"
    return None


def sanitize_filename(name: str | None) -> str:
    base = (name or "image").replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = _SAFE_NAME.sub("_", base).strip(" .") or "image"
    return cleaned[:200]


async def read_limited(file: UploadFile, limit: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    while chunk := await file.read(READ_CHUNK):
        size += len(chunk)
        if size > limit:
            raise DomainValidationError(
                f"File exceeds the {limit // (1024 * 1024)} MB limit", code="file_too_large"
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _object_key(content_type: str) -> str:
    now = datetime.now(UTC)
    folder = "videos" if content_type in VIDEO_TYPES else "images"
    return f"{folder}/{now:%Y/%m}/{uuid.uuid4().hex}.{ALLOWED_TYPES[content_type]}"


async def to_upload_out(upload: Upload, storage: ObjectStorage) -> UploadOut:
    [preview_url] = await storage.signed_urls(
        [SignedObject(key=upload.object_key, content_type=upload.content_type)]
    )
    return UploadOut(
        id=upload.id,
        original_filename=upload.original_filename,
        content_type=upload.content_type,
        file_size=upload.file_size,
        expires_at=upload.expires_at,
        preview_url=require_url(preview_url),
    )


# Photos, videos and documents together (ADR-020). The browser's copy: MAX_FILES in
# frontend/src/features/issues/upload.ts.
MAX_FILES_PER_ISSUE = 3


async def _require_waiting_room(db: AsyncSession, settings: Settings, owner_id: uuid.UUID) -> None:
    waiting = await db.scalar(
        select(func.count()).where(
            Upload.owner_id == owner_id,
            Upload.attached_at.is_(None),
            Upload.expires_at > datetime.now(UTC),
        )
    )
    if (waiting or 0) >= settings.upload_max_pending_per_user:
        raise ConflictError("Too many pending uploads; submit or remove some first")


async def _save_upload(db: AsyncSession, settings: Settings, upload: Upload) -> None:
    """Count and save as one step: uploads of one user queue here, so none slips past."""
    await db.execute(
        select(User.id).where(User.id == upload.owner_id).with_for_update(key_share=True)
    )
    await _require_waiting_room(db, settings, upload.owner_id)
    db.add(upload)
    await db.commit()


async def create_upload(
    db: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    principal: Principal,
    file: UploadFile,
) -> UploadOut:
    now = datetime.now(UTC)
    # Refuses early, before anything is read or stored; _save_upload checks again.
    await _require_waiting_room(db, settings, principal.id)

    data = await read_limited(file, settings.upload_max_bytes)
    if not data:
        raise DomainValidationError("File is empty")
    detected = detect_media_type(data)
    if detected is None:
        raise DomainValidationError(
            "Only JPEG, PNG and WebP photos and MP4 or WebM videos are accepted", code="bad_type"
        )
    # Recorders add codecs to the type: "video/webm;codecs=vp8,opus".
    declared = (file.content_type or "").split(";")[0].strip().lower()
    if declared and declared != detected:
        raise DomainValidationError(
            "File content does not match its declared type", code="bad_type"
        )

    key = _object_key(detected)
    await storage.put(key, data, detected)
    upload = Upload(
        owner_id=principal.id,
        object_key=key,
        original_filename=sanitize_filename(file.filename),
        content_type=detected,
        file_size=len(data),
        expires_at=now + timedelta(hours=settings.upload_pending_ttl_hours),
    )
    try:
        await _save_upload(db, settings, upload)
    except Exception:
        await storage.delete(key)
        raise
    return await to_upload_out(upload, storage)


async def delete_upload(
    db: AsyncSession, storage: ObjectStorage, principal: Principal, upload_id: uuid.UUID
) -> None:
    upload = await db.scalar(
        select(Upload).where(
            Upload.id == upload_id, Upload.owner_id == principal.id, Upload.attached_at.is_(None)
        )
    )
    if upload is None:
        raise NotFoundError("Upload not found")
    key = upload.object_key
    await db.delete(upload)
    await db.commit()
    await storage.delete(key)


async def count_files(db: AsyncSession, issue_id: uuid.UUID) -> int:
    """Photos, videos and documents of an issue together."""
    images = select(func.count()).where(IssueImage.issue_id == issue_id).scalar_subquery()
    documents = select(func.count()).where(IssueDocument.issue_id == issue_id).scalar_subquery()
    return await db.scalar(select(images + documents)) or 0


async def require_file_room(db: AsyncSession, issue_id: uuid.UUID, adding: int) -> None:
    """The caller holds the issue's row lock, so two additions cannot both fit."""
    if await count_files(db, issue_id) + adding > MAX_FILES_PER_ISSUE:
        raise DomainValidationError(
            f"An issue can have at most {MAX_FILES_PER_ISSUE} files", code="too_many_files"
        )


async def attach_uploads(
    db: AsyncSession,
    storage: ObjectStorage,
    principal: Principal,
    issue_id: uuid.UUID,
    upload_ids: list[uuid.UUID],
) -> int:
    """Convert verified pending uploads into issue images (caller commits).

    Every upload must belong to the caller, be unexpired, unattached, and present in storage.
    """
    unique_ids = list(dict.fromkeys(upload_ids))
    if not unique_ids:
        return 0
    await require_file_room(db, issue_id, len(unique_ids))
    now = datetime.now(UTC)
    uploads = (
        await db.scalars(
            select(Upload)
            .where(
                Upload.id.in_(unique_ids),
                Upload.owner_id == principal.id,
                Upload.attached_at.is_(None),
                Upload.expires_at > now,
            )
            .with_for_update()
        )
    ).all()
    if len(uploads) != len(unique_ids):
        raise DomainValidationError(
            "One or more uploads are invalid, expired or already used", code="invalid_uploads"
        )
    for upload in uploads:
        if not await storage.exists(upload.object_key):
            raise DomainValidationError("An upload is missing from storage", code="invalid_uploads")
        db.add(
            IssueImage(
                issue_id=issue_id,
                uploaded_by=principal.id,
                object_key=upload.object_key,
                original_filename=upload.original_filename,
                content_type=upload.content_type,
                file_size=upload.file_size,
            )
        )
        upload.attached_at = now
        upload.issue_id = issue_id
    return len(uploads)


async def cleanup_expired_uploads(db: AsyncSession, storage: ObjectStorage) -> int:
    """Delete expired, never-attached uploads and their objects."""
    now = datetime.now(UTC)
    expired = (
        await db.scalars(
            select(Upload).where(Upload.attached_at.is_(None), Upload.expires_at <= now)
        )
    ).all()
    for upload in expired:
        await storage.delete(upload.object_key)
    if expired:
        await db.execute(delete(Upload).where(Upload.id.in_([u.id for u in expired])))
        await db.commit()
    logger.info("cleaned up %d expired uploads", len(expired))
    return len(expired)
