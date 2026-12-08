"""Supporting PDF documents on financial issues (owner decision 2026-12-07).

Uploaded directly to an existing issue (no pending stage): validated by file signature,
stored under a server-generated key in the private bucket, and served only through
short-lived signed links that download as attachments.
"""

import uuid
from datetime import UTC, datetime

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainValidationError, NotFoundError, PermissionDeniedError
from app.core.permissions import Principal
from app.models import IssueDocument, User
from app.models.enums import IssueStatus
from app.schemas.issue import DocumentOut, PersonRef
from app.services.issue_access import load_issue_for
from app.services.signed_urls import SignedObject
from app.services.storage import ObjectStorage, require_url
from app.services.upload_service import read_limited, sanitize_filename

PDF_TYPE = "application/pdf"
PDF_SIGNATURE = b"%PDF-"


def _object_key() -> str:
    now = datetime.now(UTC)
    return f"documents/{now:%Y/%m}/{uuid.uuid4().hex}.pdf"


async def _read_pdf(file: UploadFile, settings: Settings) -> bytes:
    data = await read_limited(file, settings.upload_max_bytes)
    if not data:
        raise DomainValidationError("File is empty")
    if not data.startswith(PDF_SIGNATURE):
        raise DomainValidationError("Only PDF documents are accepted", code="bad_type")
    declared = (file.content_type or "").lower()
    if declared and declared != PDF_TYPE:
        raise DomainValidationError(
            "File content does not match its declared type", code="bad_type"
        )
    return data


async def list_documents(
    db: AsyncSession, storage: ObjectStorage, principal: Principal, issue_id: uuid.UUID
) -> list[DocumentOut]:
    # Authorise issue access before issuing any object URL.
    await load_issue_for(db, principal, issue_id)
    rows = await db.execute(
        select(IssueDocument, User)
        .join(User, User.id == IssueDocument.uploaded_by)
        .where(IssueDocument.issue_id == issue_id)
        .order_by(IssueDocument.created_at.asc(), IssueDocument.id)
    )
    pairs = rows.all()
    urls = await storage.signed_urls(
        [
            SignedObject(doc.object_key, doc.content_type, download_name=doc.original_filename)
            for doc, _ in pairs
        ]
    )
    return [
        DocumentOut(
            id=doc.id,
            original_filename=doc.original_filename,
            content_type=doc.content_type,
            file_size=doc.file_size,
            uploaded_by=PersonRef.model_validate(user),
            created_at=doc.created_at,
            url=url,
        )
        for (doc, user), url in zip(pairs, urls, strict=True)
    ]


async def add_document(
    db: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    principal: Principal,
    issue_id: uuid.UUID,
    file: UploadFile,
) -> DocumentOut:
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    if not access.category.is_financial:
        raise DomainValidationError(
            "Supporting documents are only accepted on financial requests",
            code="documents_not_allowed",
        )
    if not access.can_add_documents:
        raise PermissionDeniedError("You cannot add documents to this issue")
    limit = settings.upload_max_documents_per_issue
    existing = await db.scalar(select(func.count()).where(IssueDocument.issue_id == issue_id))
    if (existing or 0) >= limit:
        raise DomainValidationError(
            f"An issue can have at most {limit} documents", code="too_many_documents"
        )
    data = await _read_pdf(file, settings)

    key = _object_key()
    await storage.put(key, data, PDF_TYPE)
    document = IssueDocument(
        issue_id=issue_id,
        uploaded_by=principal.id,
        object_key=key,
        original_filename=sanitize_filename(file.filename or "document.pdf"),
        content_type=PDF_TYPE,
        file_size=len(data),
    )
    db.add(document)
    try:
        await db.commit()
    except Exception:
        await storage.delete(key)
        raise
    [url] = await storage.signed_urls(
        [SignedObject(key, PDF_TYPE, download_name=document.original_filename)]
    )
    uploader = await db.get(User, principal.id)
    return DocumentOut(
        id=document.id,
        original_filename=document.original_filename,
        content_type=document.content_type,
        file_size=document.file_size,
        uploaded_by=PersonRef.model_validate(uploader),
        created_at=document.created_at,
        url=require_url(url),
    )


async def delete_document(
    db: AsyncSession,
    storage: ObjectStorage,
    principal: Principal,
    issue_id: uuid.UUID,
    document_id: uuid.UUID,
) -> None:
    access = await load_issue_for(db, principal, issue_id, for_update=True)
    document = await db.scalar(
        select(IssueDocument).where(
            IssueDocument.id == document_id, IssueDocument.issue_id == issue_id
        )
    )
    if document is None:
        raise NotFoundError("Document not found")
    own_early_document = (
        document.uploaded_by == principal.id
        and access.is_reporter
        and access.status == IssueStatus.SUBMITTED
    )
    if not (own_early_document or access.can_manage):
        raise PermissionDeniedError("You cannot remove this document")
    key = document.object_key
    await db.delete(document)
    await db.commit()
    await storage.delete(key)
