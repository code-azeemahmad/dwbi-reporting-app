import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, model_validator

from app.models.enums import SYSTEM_WIDE_ROLES, RoleName
from app.schemas.auth import RoleGrantOut
from app.schemas.common import FullName, InputSchema, Password, Schema


class RoleGrantIn(InputSchema):
    role: RoleName
    department_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def department_matches_role(self) -> "RoleGrantIn":
        system_wide = self.role in SYSTEM_WIDE_ROLES
        if system_wide and self.department_id is not None:
            raise ValueError(f"{self.role} is system-wide and takes no department")
        if not system_wide and self.department_id is None:
            raise ValueError(f"{self.role} requires a department")
        return self


def _one_department(roles: list[RoleGrantIn]) -> list[RoleGrantIn]:
    if len({r.department_id for r in roles if r.department_id}) > 1:
        raise ValueError("A user belongs to one department; use the same one for every role")
    return roles


RoleGrants = Annotated[list[RoleGrantIn], Field(min_length=1), AfterValidator(_one_department)]


class UserOut(Schema):
    id: uuid.UUID
    full_name: str
    email: str
    is_active: bool
    created_at: datetime
    roles: list[RoleGrantOut]


class UserCreate(InputSchema):
    full_name: FullName
    email: EmailStr
    password: Password
    roles: RoleGrants


class UserUpdate(InputSchema):
    full_name: FullName | None = None
    email: EmailStr | None = None
    password: Password | None = None
    roles: RoleGrants | None = None


class UserStatusUpdate(InputSchema):
    is_active: bool
