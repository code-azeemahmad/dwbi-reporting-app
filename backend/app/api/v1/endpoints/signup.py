"""Public account endpoints: teacher sign-up with email verification, and password reset.

All are throttled per client IP. Answers about codes are deliberately the same whether
or not an account exists for the address (ADR-012).
"""

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status
from pydantic import EmailStr

from app.api.v1.endpoints.auth import set_session_cookies
from app.dependencies.auth import ClientInfoDep, DbSession, SettingsDep
from app.schemas.auth import (
    CodeSentResponse,
    EmailRequest,
    MeResponse,
    ResetPasswordRequest,
    SignupDepartmentOut,
    SignupRequest,
    VerifySignupRequest,
)
from app.services import auth_service, password_service, rate_limit, signup_service
from app.services.rate_limit import RateLimit

router = APIRouter(prefix="/auth", tags=["auth"])

TOO_MANY = "Too many requests. Please wait a few minutes and try again."


def _client(request: Request, limit: RateLimit, action: str) -> rate_limit.Check:
    ip = request.client.host if request.client else "unknown"
    return limit, f"{ip}|{action}"


def _code_checks(request: Request, email: str) -> list[rate_limit.Check]:
    """A code email counts against the sender's address and against the recipient."""
    state = request.app.state
    return [
        _client(request, state.otp_request_limiter, "code"),
        (state.otp_email_limiter, auth_service.normalize_email(email)),
    ]


@router.get("/signup/departments", response_model=list[SignupDepartmentOut])
async def signup_departments(
    request: Request, db: DbSession, email: Annotated[EmailStr, Query()]
) -> list[SignupDepartmentOut]:
    await rate_limit.take(
        db, TOO_MANY, _client(request, request.app.state.otp_verify_limiter, "departments")
    )
    return await signup_service.departments_for_email(db, email)


@router.post("/signup", response_model=CodeSentResponse, status_code=status.HTTP_202_ACCEPTED)
async def signup(
    body: SignupRequest, request: Request, db: DbSession, settings: SettingsDep
) -> CodeSentResponse:
    await rate_limit.take(db, TOO_MANY, *_code_checks(request, body.email))
    return await signup_service.start_signup(db, settings, body)


@router.post(
    "/signup/resend", response_model=CodeSentResponse, status_code=status.HTTP_202_ACCEPTED
)
async def resend_signup_code(
    body: EmailRequest, request: Request, db: DbSession, settings: SettingsDep
) -> CodeSentResponse:
    await rate_limit.take(db, TOO_MANY, *_code_checks(request, body.email))
    return await signup_service.resend_signup_code(db, settings, body.email)


@router.post("/signup/verify", response_model=MeResponse)
async def verify_signup(
    body: VerifySignupRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: SettingsDep,
    client: ClientInfoDep,
) -> MeResponse:
    await rate_limit.take(
        db, TOO_MANY, _client(request, request.app.state.otp_verify_limiter, "verify")
    )
    user = await signup_service.verify_signup(db, settings, body.email, body.code)
    tokens = await auth_service.start_session(db, user, settings, client)
    set_session_cookies(response, tokens, settings)
    principal = await auth_service.load_principal(db, user.id)
    assert principal is not None  # noqa: S101 - the account was just created active
    return await auth_service.build_me(db, principal)


@router.post(
    "/password/forgot", response_model=CodeSentResponse, status_code=status.HTTP_202_ACCEPTED
)
async def forgot_password(
    body: EmailRequest, request: Request, db: DbSession, settings: SettingsDep
) -> CodeSentResponse:
    await rate_limit.take(db, TOO_MANY, *_code_checks(request, body.email))
    return await password_service.request_reset(db, settings, body.email)


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(
    body: ResetPasswordRequest, request: Request, db: DbSession, settings: SettingsDep
) -> None:
    await rate_limit.take(
        db, TOO_MANY, _client(request, request.app.state.otp_verify_limiter, "verify")
    )
    await password_service.reset_password(db, settings, body.email, body.code, body.new_password)
