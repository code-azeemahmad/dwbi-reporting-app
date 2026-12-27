"""A teacher's report reaches only their own department's chairman, for every department."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Building, Department, Floor, Notification, User, UserRole
from app.models.enums import RoleName
from app.models.user import CHAIRMAN_ROLE_ID
from app.seed import seeder
from tests.conftest import LoginAs
from tests.factories import DEFAULT_PASSWORD, make_category, make_user
from tests.issue_helpers import API


async def _ground_floors(db: AsyncSession) -> dict[str, dict[str, str]]:
    """{department code: the location fields of a report on one of its ground floors}"""
    rows = await db.execute(
        select(Department.code, Department.id, Building.id, Floor.id)
        .join(Building, Building.department_id == Department.id)
        .join(Floor, Floor.building_id == Building.id)
        .where(Floor.floor_number == 0)
    )
    return {
        code: {"department_id": str(dept), "building_id": str(building), "floor_id": str(floor)}
        for code, dept, building, floor in rows
    }


async def _report(client: AsyncClient, category_id: str, location: dict[str, str]):
    body = {
        "category_id": category_id,
        "title": "Broken fan",
        "description": "The ceiling fan does not turn.",
        "priority": "medium",
    }
    return await client.post(f"{API}/issues", json=body | location)


async def _chairmen(db: AsyncSession) -> dict[str, User]:
    rows = await db.execute(
        select(Department.code, User)
        .join(UserRole, UserRole.department_id == Department.id)
        .join(User, User.id == UserRole.user_id)
        .where(UserRole.role_id == CHAIRMAN_ROLE_ID)
    )
    return {code: user for code, user in rows}  # noqa: C416


async def test_teachers_report_only_to_their_own_chairman(
    db: AsyncSession, login_as: LoginAs
) -> None:
    departments = await seeder.seed_organization(db)
    await seeder.seed_demo_users(db, departments, DEFAULT_PASSWORD)
    category_id = str((await make_category(db)).id)
    places = await _ground_floors(db)
    chairmen = await _chairmen(db)
    assert len(places) == len(chairmen) == 15
    issue_ids = {}

    for code, dept in departments.items():
        teacher = await login_as(await make_user(db, (RoleName.TEACHER, dept.id)))
        own_department = {"department_id": str(dept.id)}
        for other, place in places.items():
            response = await _report(teacher, category_id, place)
            if other == code:
                assert response.status_code == 201, response.text
                issue_ids[code] = response.json()["id"]
                continue
            assert response.status_code == 403, f"{code} teacher reported to {other}"
            # Their own department, but a building of the other one.
            disguised = await _report(teacher, category_id, place | own_department)
            assert disguised.status_code == 422, f"{code} report with a building of {other}"

    notified = await db.execute(select(Notification.issue_id, Notification.recipient_id))
    assert {(str(issue), user) for issue, user in notified} == {
        (issue_ids[code], chairman.id) for code, chairman in chairmen.items()
    }
    for code, user in chairmen.items():
        chairman = await login_as(user)
        listed = (await chairman.get(f"{API}/issues")).json()["items"]
        assert [i["id"] for i in listed] == [issue_ids[code]]
        for other, issue_id in issue_ids.items():
            status = (await chairman.get(f"{API}/issues/{issue_id}")).status_code
            assert status == (200 if other == code else 404), f"{code} chairman, {other} issue"
