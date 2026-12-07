import uuid

from pydantic import EmailStr, Field

from app.models.enums import RoleName
from app.schemas.common import InputSchema, Schema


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
