"""Authentication dependencies: resolve the current principal from the access-token cookie."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.permissions import Principal
from app.core.security import decode_access_token
from app.dependencies.db import get_db
from app.services import auth_service
from app.services.storage import ObjectStorage

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
DbSession = Annotated[AsyncSession, Depends(get_db)]


def _extract_token(request: Request) -> str | None:
    token = request.cookies.get(ACCESS_COOKIE)
    if token:
        return token
    header = request.headers.get("Authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() == "bearer" and value:
        return value
    return None


async def get_current_principal(
    request: Request, db: DbSession, settings: SettingsDep
) -> Principal:
    token = _extract_token(request)
    user_id = decode_access_token(token, settings) if token else None
    if user_id is None:
        raise AuthenticationError("Authentication required")
    principal = await auth_service.load_principal(db, user_id)
    if principal is None:
        raise AuthenticationError("Authentication required")
    return principal


CurrentPrincipal = Annotated[Principal, Depends(get_current_principal)]


async def require_admin(principal: CurrentPrincipal) -> Principal:
    if not principal.is_admin:
        raise PermissionDeniedError("System administrator role required")
    return principal


AdminPrincipal = Annotated[Principal, Depends(require_admin)]


def get_storage(request: Request) -> ObjectStorage:
    return request.app.state.storage


StorageDep = Annotated[ObjectStorage, Depends(get_storage)]
