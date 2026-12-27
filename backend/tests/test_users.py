from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import RoleName
from tests.conftest import LoginAs
from tests.factories import make_location, make_user

API = "/api/v1"


async def test_admin_creates_user_with_department_roles(
    db: AsyncSession, login_as: LoginAs, anon
) -> None:
    loc = await make_location(db)
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))

    response = await admin.post(
        f"{API}/users",
        json={
            "full_name": "Dr. Rahman",
            "email": "Rahman@Example.edu",
            "password": "a-strong-password",
            "roles": [{"role": "teacher", "department_id": str(loc.department.id)}],
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "rahman@example.edu"
    login = await anon.post(
        f"{API}/auth/login", json={"email": "rahman@example.edu", "password": "a-strong-password"}
    )
    assert login.status_code == 200


async def test_departmental_role_requires_department(db: AsyncSession, login_as: LoginAs) -> None:
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))

    response = await admin.post(
        f"{API}/users",
        json={
            "full_name": "X",
            "email": "x@example.edu",
            "password": "a-strong-password",
            "roles": [{"role": "teacher"}],
        },
    )

    assert response.status_code == 422


async def test_duplicate_email_conflicts(db: AsyncSession, login_as: LoginAs) -> None:
    existing = await make_user(db)
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))

    response = await admin.post(
        f"{API}/users",
        json={
            "full_name": "Dup",
            "email": existing.email,
            "password": "a-strong-password",
            "roles": [{"role": "system_admin"}],
        },
    )

    assert response.status_code == 409


async def test_teacher_cannot_list_users(db: AsyncSession, login_as: LoginAs) -> None:
    loc = await make_location(db)
    teacher = await login_as(await make_user(db, (RoleName.TEACHER, loc.department.id)))

    assert (await teacher.get(f"{API}/users")).status_code == 403


async def test_admin_cannot_deactivate_self(db: AsyncSession, login_as: LoginAs) -> None:
    admin_user = await make_user(db, (RoleName.SYSTEM_ADMIN, None))
    admin = await login_as(admin_user)

    response = await admin.patch(f"{API}/users/{admin_user.id}/status", json={"is_active": False})

    assert response.status_code == 403


def _user_body(email: str, *roles: tuple[str, object]) -> dict:
    return {
        "full_name": "New Person",
        "email": email,
        "password": "a-strong-password",
        "roles": [
            {"role": r, "department_id": str(dept.id) if dept else None} for r, dept in roles
        ],
    }


async def test_department_has_one_chairman(db: AsyncSession, login_as: LoginAs) -> None:
    dept = (await make_location(db)).department
    other = (await make_location(db)).department
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    first = await admin.post(f"{API}/users", json=_user_body("a@x.edu", ("chairman", dept)))
    assert first.status_code == 201

    second = await admin.post(f"{API}/users", json=_user_body("b@x.edu", ("chairman", dept)))
    elsewhere = await admin.post(f"{API}/users", json=_user_body("c@x.edu", ("chairman", other)))

    assert second.status_code == 409
    assert "already has a chairman" in second.json()["error"]["message"]
    assert elsewhere.status_code == 201
    # The refused account was not half-created.
    assert (await admin.get(f"{API}/users", params={"q": "b@x.edu"})).json()["total"] == 0


async def test_chairmanship_is_handed_over(db: AsyncSession, login_as: LoginAs) -> None:
    dept = (await make_location(db)).department
    old = await make_user(db, (RoleName.CHAIRMAN, dept.id))
    new = await make_user(db, (RoleName.TEACHER, dept.id))
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    as_role = lambda role: {"roles": [{"role": role, "department_id": str(dept.id)}]}  # noqa: E731

    too_early = await admin.patch(f"{API}/users/{new.id}", json=as_role("chairman"))
    unchanged = await admin.patch(f"{API}/users/{old.id}", json=as_role("chairman"))
    stepped_down = await admin.patch(f"{API}/users/{old.id}", json=as_role("teacher"))
    appointed = await admin.patch(f"{API}/users/{new.id}", json=as_role("chairman"))

    assert too_early.status_code == 409
    assert unchanged.status_code == 200  # saving the current chairman again is fine
    assert stepped_down.status_code == 200
    assert appointed.status_code == 200


async def test_user_belongs_to_one_department(db: AsyncSession, login_as: LoginAs) -> None:
    a = (await make_location(db)).department
    b = (await make_location(db)).department
    person = await make_user(db, (RoleName.TEACHER, a.id))
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    both = _user_body("two@x.edu", ("teacher", a), ("chairman", b))

    created = await admin.post(f"{API}/users", json=both)
    updated = await admin.patch(f"{API}/users/{person.id}", json={"roles": both["roles"]})
    same = await admin.post(
        f"{API}/users", json=_user_body("one@x.edu", ("teacher", a), ("chairman", a))
    )

    assert created.status_code == 422
    assert updated.status_code == 422
    assert same.status_code == 201


async def test_removed_roles_are_refused(db: AsyncSession, login_as: LoginAs) -> None:
    dept = (await make_location(db)).department
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))

    for role in ("convenience_officer", "maintenance_staff"):
        response = await admin.post(f"{API}/users", json=_user_body("o@x.edu", (role, dept)))
        assert response.status_code == 422, role


async def test_taking_a_used_email_while_changing_roles_conflicts(
    db: AsyncSession, login_as: LoginAs
) -> None:
    dept = (await make_location(db)).department
    taken = await make_user(db)
    person = await make_user(db, (RoleName.TEACHER, dept.id))
    admin = await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None)))
    roles = [{"role": "chairman", "department_id": str(dept.id)}]

    response = await admin.patch(
        f"{API}/users/{person.id}", json={"email": taken.email, "roles": roles}
    )

    assert response.status_code == 409
    assert "email" in response.json()["error"]["message"]
