import uuid
from datetime import datetime
from typing import Annotated

from pydantic import Field, StringConstraints, field_validator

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
# A DNS name with at least one dot, e.g. "uet.edu.pk" (stored lower-case, no "@").
EmailDomain = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=253,
        pattern=r"^([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$",
    ),
]
MAX_EMAIL_DOMAINS = 20


def _unique_domains(domains: list[str] | None) -> list[str] | None:
    return None if domains is None else list(dict.fromkeys(domains))


class DepartmentOut(Schema):
    id: uuid.UUID
    name: str
    code: str
    description: str | None
    is_active: bool
    email_domains: list[str]
    created_at: datetime


class DepartmentCreate(InputSchema):
    name: Name
    code: Code
    description: Description | None = None
    email_domains: list[EmailDomain] = Field(default_factory=list, max_length=MAX_EMAIL_DOMAINS)

    _dedupe = field_validator("email_domains")(_unique_domains)


class DepartmentUpdate(InputSchema):
    name: Name | None = None
    code: Code | None = None
    description: Description | None = None
    is_active: bool | None = None
    email_domains: list[EmailDomain] | None = Field(default=None, max_length=MAX_EMAIL_DOMAINS)

    _dedupe = field_validator("email_domains")(_unique_domains)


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


# Same limits as an issue's title and description, so a template is always submittable.
TemplateTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)
]
TemplateDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]


class CategoryOut(Schema):
    id: uuid.UUID
    name: str
    description: str | None
    is_financial: bool
    is_active: bool
    template_title: str | None
    template_description: str | None


class CategoryCreate(InputSchema):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: Description | None = None
    is_financial: bool = False
    template_title: TemplateTitle | None = None
    template_description: TemplateDescription | None = None


class CategoryUpdate(InputSchema):
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
        | None
    ) = None
    description: Description | None = None
    is_financial: bool | None = None
    is_active: bool | None = None
    template_title: TemplateTitle | None = None
    template_description: TemplateDescription | None = None
