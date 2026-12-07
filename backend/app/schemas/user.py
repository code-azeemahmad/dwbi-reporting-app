import uuid
from datetime import datetime
from typing import Annotated

from pydantic import EmailStr, Field, StringConstraints, model_validator

from app.models.enums import RoleName
from app.schemas.auth import RoleGrantOut
from app.schemas.common import InputSchema, Schema

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Password = Annotated[str, Field(min_length=10, max_length=128)]


class RoleGrantIn(InputSchema):
    role: RoleName
    department_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def department_matches_role(self) -> "RoleGrantIn":
        if self.role == RoleName.SYSTEM_ADMIN and self.department_id is not None:
            raise ValueError("system_admin is system-wide and takes no department")
        if self.role != RoleName.SYSTEM_ADMIN and self.department_id is None:
            raise ValueError(f"{self.role} requires a department")
        return self


class UserOut(Schema):
    id: uuid.UUID
    full_name: str
    email: str
    is_active: bool
    created_at: datetime
    roles: list[RoleGrantOut]


class UserSummary(Schema):
    id: uuid.UUID
    full_name: str
    email: str


class UserCreate(InputSchema):
    full_name: FullName
    email: EmailStr
    password: Password
    roles: list[RoleGrantIn] = Field(min_length=1)


class UserUpdate(InputSchema):
    full_name: FullName | None = None
    email: EmailStr | None = None
    password: Password | None = None
    roles: list[RoleGrantIn] | None = Field(default=None, min_length=1)


class UserStatusUpdate(InputSchema):
    is_active: bool
