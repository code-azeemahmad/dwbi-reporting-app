"""Authentication endpoints. Tokens are only ever sent as HttpOnly cookies."""

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse

from app.core.config import Settings
from app.core.errors import AuthenticationError, RateLimitedError, error_body
from app.dependencies.auth import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    CurrentPrincipal,
    DbSession,
    SettingsDep,
)
from app.schemas.auth import LoginRequest, MeResponse
from app.services import auth_service
from app.services.auth_service import SessionTokens

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_PATH = "/api/v1/auth"


def _set_session_cookies(response: Response, tokens: SessionTokens, settings: Settings) -> None:
    common = {"httponly": True, "secure": settings.secure_cookies, "samesite": "lax"}
    response.set_cookie(
        ACCESS_COOKIE,
        tokens.access_token,
        max_age=settings.access_token_ttl_minutes * 60,
        path="/",
        **common,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=settings.refresh_token_ttl_days * 86400,
        path=REFRESH_COOKIE_PATH,
        **common,
    )


def _clear_session_cookies(response: Response, settings: Settings) -> None:
    common = {"httponly": True, "secure": settings.secure_cookies, "samesite": "lax"}
    response.delete_cookie(ACCESS_COOKIE, path="/", **common)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH, **common)


@router.post("/login", response_model=MeResponse)
async def login(
    body: LoginRequest, request: Request, response: Response, db: DbSession, settings: SettingsDep
) -> MeResponse:
    client_ip = request.client.host if request.client else "unknown"
    email = body.email.lower()
    checks = [
        (request.app.state.login_limiter, f"{client_ip}|{email}"),
        (request.app.state.account_login_limiter, email),
    ]
    if any(limiter.is_limited(key) for limiter, key in checks):
        raise RateLimitedError("Too many login attempts. Try again later.")
    try:
        user = await auth_service.authenticate(db, body.email, body.password)
    except AuthenticationError:
        for limiter, key in checks:
            limiter.hit(key)
        raise
    for limiter, key in checks:
        limiter.reset(key)
    tokens = await auth_service.start_session(db, user, settings)
    _set_session_cookies(response, tokens, settings)
    principal = await auth_service.load_principal(db, user.id)
    assert principal is not None  # noqa: S101 - user was just authenticated as active
    return await auth_service.build_me(db, principal)


@router.post("/refresh", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def refresh(request: Request, db: DbSession, settings: SettingsDep) -> Response:
    raw = request.cookies.get(REFRESH_COOKIE)
    try:
        if not raw:
            raise AuthenticationError("No session")
        tokens = await auth_service.rotate_session(db, raw, settings)
    except AuthenticationError as exc:
        # Build the error response here so the stale cookies are cleared on it.
        failed = JSONResponse(error_body(exc.code, exc.message), status_code=exc.status_code)
        _clear_session_cookies(failed, settings)
        return failed
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _set_session_cookies(response, tokens, settings)
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request, response: Response, db: DbSession, settings: SettingsDep
) -> None:
    await auth_service.end_session(db, request.cookies.get(REFRESH_COOKIE))
    _clear_session_cookies(response, settings)


@router.get("/me", response_model=MeResponse)
async def me(principal: CurrentPrincipal, db: DbSession) -> MeResponse:
    return await auth_service.build_me(db, principal)
