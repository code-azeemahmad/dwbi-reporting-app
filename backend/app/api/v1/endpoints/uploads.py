"""Pending image uploads (ADR-P001) and signed object downloads (ADR-005)."""

import uuid

from fastapi import APIRouter, File, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.core.errors import NotFoundError
from app.dependencies.auth import CurrentPrincipal, DbSession, SettingsDep, StorageDep
from app.schemas.issue import UploadOut
from app.services import upload_service
from app.services.signed_urls import verify_object_token
from app.services.storage import InvalidObjectKeyError, LocalObjectStorage

router = APIRouter(tags=["uploads"])


@router.post("/uploads", response_model=UploadOut, status_code=status.HTTP_201_CREATED)
async def create_upload(
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    storage: StorageDep,
    file: UploadFile = File(...),  # noqa: B008
):
    return await upload_service.create_upload(db, storage, settings, principal, file)


@router.delete("/uploads/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_upload(
    upload_id: uuid.UUID, principal: CurrentPrincipal, db: DbSession, storage: StorageDep
) -> Response:
    await upload_service.delete_upload(db, storage, principal, upload_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/files/{token}", include_in_schema=False)
async def get_file(token: str, settings: SettingsDep, storage: StorageDep) -> FileResponse:
    """Serve an object for a valid, unexpired signed token (issued only after authorisation)."""
    # Only the local backend serves bytes itself; Supabase URLs point at Supabase.
    if not isinstance(storage, LocalObjectStorage):
        raise NotFoundError("File not found or link expired")
    signed = verify_object_token(token, settings)
    if signed is None:
        raise NotFoundError("File not found or link expired")
    try:
        path = storage.local_path(signed.key)
    except InvalidObjectKeyError as exc:
        raise NotFoundError("File not found or link expired") from exc
    if not path.is_file():
        raise NotFoundError("File not found or link expired")
    return FileResponse(
        path,
        media_type=signed.content_type,
        # Documents download as attachments; images render inline.
        filename=signed.download_name,
        headers={
            "Cache-Control": f"private, max-age={settings.signed_url_ttl_seconds}",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cross-Origin-Resource-Policy": "same-site",
        },
    )
