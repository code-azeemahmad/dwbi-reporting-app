from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import make_location, make_user

API = "/api/v1"


async def _admin(db: AsyncSession, login_as: LoginAs) -> AsyncClient:
    return await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))


async def test_admin_builds_configurable_hierarchy(db: AsyncSession, login_as: LoginAs) -> None:
    admin = await _admin(db, login_as)

    dept = await admin.post(f"{API}/departments", json={"name": "Physics", "code": "phy"})
    assert dept.status_code == 201
    assert dept.json()["code"] == "PHY"
    building = await admin.post(
        f"{API}/buildings", json={"department_id": dept.json()["id"], "name": "Science Block"}
    )
    floor = await admin.post(
        f"{API}/floors",
        json={"building_id": building.json()["id"], "name": "Third", "floor_number": 3},
    )
    room = await admin.post(
        f"{API}/rooms", json={"floor_id": floor.json()["id"], "room_number": "301"}
    )
    assert room.status_code == 201

    rooms = await admin.get(f"{API}/rooms", params={"floor_id": floor.json()["id"]})
    assert [r["room_number"] for r in rooms.json()] == ["301"]


async def test_duplicate_department_code_conflicts(db: AsyncSession, login_as: LoginAs) -> None:
    admin = await _admin(db, login_as)
    await admin.post(f"{API}/departments", json={"name": "Physics", "code": "PHY"})

    response = await admin.post(f"{API}/departments", json={"name": "Phys 2", "code": "phy"})

    assert response.status_code == 409


async def test_non_admin_cannot_modify_configuration(db: AsyncSession, login_as: LoginAs) -> None:
    loc = await make_location(db)
    chairman = await login_as(await make_user(db, (RoleName.CHAIRMAN, loc.department.id)))

    created = await chairman.post(f"{API}/departments", json={"name": "X", "code": "XX"})
    category = await chairman.post(f"{API}/categories", json={"name": "Hack"})

    assert created.status_code == 403
    assert category.status_code == 403


async def test_inactive_entries_hidden_from_non_admin(db: AsyncSession, login_as: LoginAs) -> None:
    loc = await make_location(db)
    admin = await _admin(db, login_as)
    teacher = await login_as(await make_user(db, (RoleName.TEACHER, loc.department.id)))
    await admin.patch(f"{API}/rooms/{loc.room.id}", json={"is_active": False})

    teacher_rooms = await teacher.get(
        f"{API}/rooms", params={"floor_id": str(loc.floor.id), "include_inactive": True}
    )
    admin_rooms = await admin.get(
        f"{API}/rooms", params={"floor_id": str(loc.floor.id), "include_inactive": True}
    )

    assert teacher_rooms.json() == []
    assert len(admin_rooms.json()) == 1


async def test_unknown_fields_rejected(db: AsyncSession, login_as: LoginAs) -> None:
    admin = await _admin(db, login_as)

    response = await admin.post(
        f"{API}/categories", json={"name": "Lighting", "id": "00000000-0000-0000-0000-000000000000"}
    )

    assert response.status_code == 422


async def test_admin_sets_signup_email_domains_normalized_and_deduplicated(
    db: AsyncSession, login_as: LoginAs
) -> None:
    admin = await _admin(db, login_as)
    dept = await admin.post(
        f"{API}/departments",
        json={"name": "Physics", "code": "PHY", "email_domains": ["UET.edu.pk", "uet.edu.pk"]},
    )
    assert dept.json()["email_domains"] == ["uet.edu.pk"]

    cleared = await admin.patch(
        f"{API}/departments/{dept.json()['id']}", json={"email_domains": []}
    )

    assert cleared.status_code == 200
    assert cleared.json()["email_domains"] == []


async def test_invalid_signup_email_domains_rejected(db: AsyncSession, login_as: LoginAs) -> None:
    admin = await _admin(db, login_as)

    for bad in ["@uet.edu.pk", "teacher@uet.edu.pk", "localhost", "uet edu.pk", "-x.com"]:
        response = await admin.post(
            f"{API}/departments", json={"name": "X", "code": "XX", "email_domains": [bad]}
        )
        assert response.status_code == 422, bad


async def test_category_report_template_round_trip(db: AsyncSession, login_as: LoginAs) -> None:
    loc = await make_location(db)
    admin = await _admin(db, login_as)
    teacher = await login_as(await make_user(db, (RoleName.TEACHER, loc.department.id)))

    created = await admin.post(
        f"{API}/categories",
        json={
            "name": "Air conditioning",
            "template_title": "  AC not cooling  ",
            "template_description": "The air conditioner is not cooling.",
        },
    )
    category_id = created.json()["id"]
    seen_by_teacher = next(
        c for c in (await teacher.get(f"{API}/categories")).json() if c["id"] == category_id
    )
    cleared = await admin.patch(
        f"{API}/categories/{category_id}",
        json={"template_title": None, "template_description": None},
    )

    assert created.status_code == 201
    assert seen_by_teacher["template_title"] == "AC not cooling"
    assert seen_by_teacher["template_description"] == "The air conditioner is not cooling."
    assert cleared.json()["template_title"] is None
    assert cleared.json()["template_description"] is None


async def test_category_template_title_follows_issue_title_rules(
    db: AsyncSession, login_as: LoginAs
) -> None:
    admin = await _admin(db, login_as)

    too_short = await admin.post(
        f"{API}/categories", json={"name": "Doors", "template_title": "ab"}
    )
    too_long = await admin.post(
        f"{API}/categories", json={"name": "Windows", "template_description": "x" * 5001}
    )

    assert too_short.status_code == 422
    assert too_long.status_code == 422


async def test_rooms_are_listed_in_natural_number_order(
    db: AsyncSession, login_as: LoginAs
) -> None:
    loc = await make_location(db)
    admin = await _admin(db, login_as)
    for number in ["N10", "N7", "Lab", "N12", "N9"]:
        created = await admin.post(
            f"{API}/rooms", json={"floor_id": str(loc.floor.id), "room_number": number}
        )
        assert created.status_code == 201

    rooms = await admin.get(f"{API}/rooms", params={"floor_id": str(loc.floor.id)})

    assert [r["room_number"] for r in rooms.json()] == ["101", "Lab", "N7", "N9", "N10", "N12"]
