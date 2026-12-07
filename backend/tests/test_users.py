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


async def test_maintenance_staff_lookup_is_department_scoped(
    db: AsyncSession, login_as: LoginAs
) -> None:
    a = await make_location(db)
    b = await make_location(db)
    staff_a = await make_user(db, (RoleName.MAINTENANCE_STAFF, a.department.id))
    await make_user(db, (RoleName.MAINTENANCE_STAFF, b.department.id))
    officer_a = await login_as(await make_user(db, (RoleName.CONVENIENCE_OFFICER, a.department.id)))

    own = await officer_a.get(
        f"{API}/users/maintenance-staff", params={"department_id": str(a.department.id)}
    )
    other = await officer_a.get(
        f"{API}/users/maintenance-staff", params={"department_id": str(b.department.id)}
    )

    assert [u["id"] for u in own.json()] == [str(staff_a.id)]
    assert other.status_code == 403
