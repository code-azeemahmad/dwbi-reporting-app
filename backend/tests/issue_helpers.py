"""Helpers for issue workflow tests."""

from dataclasses import dataclass

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IssueCategory, User
from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import Location, make_category, make_location, make_user

API = "/api/v1"
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64


@dataclass
class Dept:
    loc: Location
    category: IssueCategory
    financial: IssueCategory
    teacher: User
    teacher2: User
    officer: User
    chairman: User
    staff: User


async def make_dept(db: AsyncSession) -> Dept:
    loc = await make_location(db)
    dept_id = loc.department.id
    return Dept(
        loc=loc,
        category=await make_category(db),
        financial=await make_category(db, is_financial=True),
        teacher=await make_user(db, (RoleName.TEACHER, dept_id)),
        teacher2=await make_user(db, (RoleName.TEACHER, dept_id)),
        officer=await make_user(db, (RoleName.CONVENIENCE_OFFICER, dept_id)),
        chairman=await make_user(db, (RoleName.CHAIRMAN, dept_id)),
        staff=await make_user(db, (RoleName.MAINTENANCE_STAFF, dept_id)),
    )


def issue_payload(d: Dept, **overrides) -> dict:
    payload = {
        "department_id": str(d.loc.department.id),
        "building_id": str(d.loc.building.id),
        "floor_id": str(d.loc.floor.id),
        "room_id": str(d.loc.room.id),
        "category_id": str(d.category.id),
        "title": "Broken projector",
        "description": "The projector does not turn on.",
        "priority": "medium",
    }
    payload.update(overrides)
    return payload


async def upload(client: AsyncClient, data: bytes = PNG_BYTES, ctype: str = "image/png"):
    return await client.post(f"{API}/uploads", files={"file": ("photo.png", data, ctype)})


async def create_issue(client: AsyncClient, d: Dept, **overrides) -> dict:
    response = await client.post(f"{API}/issues", json=issue_payload(d, **overrides))
    assert response.status_code == 201, response.text
    return response.json()


async def set_status(client: AsyncClient, issue_id: str, status: str, reason: str | None = None):
    body = {"status": status} | ({"reason": reason} if reason else {})
    return await client.patch(f"{API}/issues/{issue_id}/status", json=body)


async def approved_issue(d: Dept, login_as: LoginAs) -> tuple[dict, AsyncClient]:
    teacher = await login_as(d.teacher)
    officer = await login_as(d.officer)
    issue = await create_issue(teacher, d)
    assert (await set_status(officer, issue["id"], "under_review")).status_code == 200
    assert (await set_status(officer, issue["id"], "approved")).status_code == 200
    return issue, officer
