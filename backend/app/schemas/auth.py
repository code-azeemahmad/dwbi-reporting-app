import uuid
from datetime import datetime
from typing import Annotated

from pydantic import EmailStr, Field, StringConstraints

from app.models.enums import RoleName
from app.schemas.common import FullName, InputSchema, Password, Schema

OtpCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{6}$")]


class LoginRequest(InputSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class RoleGrantOut(Schema):
    role: RoleName
    department_id: uuid.UUID | None
    department_name: str | None = None


class MeResponse(Schema):
    id: uuid.UUID
    full_name: str
    email: str
    is_active: bool
    roles: list[RoleGrantOut]


class SessionOut(Schema):
    id: uuid.UUID
    started_at: datetime
    last_used_at: datetime
    expires_at: datetime
    user_agent: str | None
    ip_address: str | None
    current: bool


class SignupDepartmentOut(Schema):
    id: uuid.UUID
    name: str


class SignupRequest(InputSchema):
    full_name: FullName
    email: EmailStr
    password: Password
    department_id: uuid.UUID


class EmailRequest(InputSchema):
    email: EmailStr


class CodeSentResponse(Schema):
    """Returned whether or not a code was actually sent, so it never reveals accounts."""

    email: str
    expires_in_seconds: int
    resend_after_seconds: int


class VerifySignupRequest(InputSchema):
    email: EmailStr
    code: OtpCode


class ResetPasswordRequest(InputSchema):
    email: EmailStr
    code: OtpCode
    new_password: Password


class ChangePasswordRequest(InputSchema):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: Password
