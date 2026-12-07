import uuid
from datetime import datetime
from typing import Annotated

from pydantic import Field, StringConstraints

from app.schemas.common import InputSchema, Schema

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=2,
        max_length=20,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class DepartmentOut(Schema):
    id: uuid.UUID
    name: str
    code: str
    description: str | None
    is_active: bool
    created_at: datetime


class DepartmentCreate(InputSchema):
    name: Name
    code: Code
    description: Description | None = None


class DepartmentUpdate(InputSchema):
    name: Name | None = None
    code: Code | None = None
    description: Description | None = None
    is_active: bool | None = None


class BuildingOut(Schema):
    id: uuid.UUID
    department_id: uuid.UUID
    name: str
    address: str | None
    is_active: bool


class BuildingCreate(InputSchema):
    department_id: uuid.UUID
    name: Name
    address: Description | None = None


class BuildingUpdate(InputSchema):
    name: Name | None = None
    address: Description | None = None
    is_active: bool | None = None


class FloorOut(Schema):
    id: uuid.UUID
    building_id: uuid.UUID
    name: str
    floor_number: int
    is_active: bool


class FloorCreate(InputSchema):
    building_id: uuid.UUID
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    floor_number: int = Field(ge=-10, le=200)


class FloorUpdate(InputSchema):
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
        | None
    ) = None
    floor_number: int | None = Field(default=None, ge=-10, le=200)
    is_active: bool | None = None


RoomNumber = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class RoomOut(Schema):
    id: uuid.UUID
    floor_id: uuid.UUID
    room_number: str
    room_name: str | None
    is_active: bool


class RoomCreate(InputSchema):
    floor_id: uuid.UUID
    room_number: RoomNumber
    room_name: Name | None = None


class RoomUpdate(InputSchema):
    room_number: RoomNumber | None = None
    room_name: Name | None = None
    is_active: bool | None = None


class CategoryOut(Schema):
    id: uuid.UUID
    name: str
    description: str | None
    is_financial: bool
    is_active: bool


class CategoryCreate(InputSchema):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: Description | None = None
    is_financial: bool = False


class CategoryUpdate(InputSchema):
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
        | None
    ) = None
    description: Description | None = None
    is_financial: bool | None = None
    is_active: bool | None = None
