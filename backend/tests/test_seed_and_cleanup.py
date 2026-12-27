from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Building,
    Department,
    Floor,
    IssueCategory,
    Role,
    Room,
    Upload,
    User,
    UserRole,
)
from app.models.enums import RoleName
from app.models.user import CHAIRMAN_ROLE_ID
from app.seed import seeder
from app.services.upload_service import cleanup_expired_uploads
from tests.factories import make_user

DEPARTMENT_CODES = {
    *("CHE", "CIV", "MEC", "ELE", "MCT", "DSC", "HUM", "ISL"),
    *("CSE", "TRN", "POL", "AUT", "KICS", "PHY", "MTH"),
}
PASSWORD = "long-enough-password"  # noqa: S105


async def _layout(db: AsyncSession, code: str) -> dict[str, dict[tuple[int, str], list[str]]]:
    """{building: {(level, floor name): [rooms]}} of one department."""
    rows = await db.execute(
        select(Building.name, Floor.floor_number, Floor.name, Room.room_number)
        .join(Floor, Floor.building_id == Building.id)
        .join(Room, Room.floor_id == Floor.id)
        .join(Department, Department.id == Building.department_id)
        .where(Department.code == code)
    )
    layout: dict = {}
    for building, level, floor, room in rows:
        layout.setdefault(building, {}).setdefault((level, floor), []).append(room)
    return {
        b: {f: sorted(r, key=lambda n: (len(n), n)) for f, r in floors.items()}
        for b, floors in layout.items()
    }


async def test_seed_is_idempotent_and_covers_the_university(db: AsyncSession) -> None:
    counts = []
    for _ in range(2):
        await seeder.seed_organization(db)
        await seeder.seed_categories(db)
        await seeder.seed_admin(db, "Admin@Example.edu", PASSWORD)
        await db.commit()
        counts.append(
            [
                await db.scalar(select(func.count()).select_from(model))
                for model in (Department, Building, Floor, Room, IssueCategory, User)
            ]
        )

    assert counts[0] == counts[1]
    departments = (await db.scalars(select(Department))).all()
    assert {d.code for d in departments} == DEPARTMENT_CODES
    # Staff addresses only: students must not become teachers.
    assert all(d.email_domains == ["uet.edu.pk"] for d in departments)
    assert await db.scalar(select(func.count()).select_from(IssueCategory)) == 8
    financial = await db.scalar(select(IssueCategory).where(IssueCategory.is_financial.is_(True)))
    assert financial.name == "Financial"
    cleanliness = await db.scalar(select(IssueCategory).where(IssueCategory.name == "Cleanliness"))
    assert cleanliness.template_title and cleanliness.template_description


async def test_computer_science_has_lecture_theatres_and_labs(db: AsyncSession) -> None:
    await seeder.seed_organization(db)

    assert await _layout(db, "CSE") == {
        "CS Lecture Theatres": {
            (0, "Ground Floor"): [f"N{i}" for i in range(1, 7)],
            (1, "First Floor"): [f"N{i}" for i in range(7, 13)],
        },
        "CS Labs": {
            (0, "Ground Floor"): ["Lab 1", "Lab 2"],
            (1, "First Floor"): ["Lab 3", "Lab 4"],
        },
    }


async def test_other_departments_have_one_building_with_two_floors(db: AsyncSession) -> None:
    await seeder.seed_organization(db)

    for code in DEPARTMENT_CODES - {"CSE"}:
        [floors] = (await _layout(db, code)).values()
        assert set(floors) == {(0, "Ground Floor"), (1, "First Floor")}, code
        assert all(4 <= len(rooms) <= 8 for rooms in floors.values()), code


async def test_seed_never_changes_an_existing_department(db: AsyncSession) -> None:
    db.add(Department(name="Edited name", code="CSE", email_domains=["custom.edu"]))
    await db.commit()

    await seeder.seed_organization(db)

    cse = await db.scalar(select(Department).where(Department.code == "CSE"))
    assert (cse.name, cse.email_domains) == ("Edited name", ["custom.edu"])
    assert await _layout(db, "CSE") == {}
    assert await db.scalar(select(func.count()).select_from(Department)) == 15


async def test_demo_seed_gives_every_department_one_chairman(db: AsyncSession) -> None:
    departments = await seeder.seed_organization(db)
    appointed = await make_user(db, (RoleName.CHAIRMAN, departments["CIV"].id))
    for _ in range(2):
        await seeder.seed_demo_users(db, departments, PASSWORD)
        await db.commit()

    rows = await db.execute(
        select(Department.code, User.email)
        .join(UserRole, UserRole.department_id == Department.id)
        .join(User, User.id == UserRole.user_id)
        .where(UserRole.role_id == CHAIRMAN_ROLE_ID)
    )
    chairmen = dict(rows.all())
    assert set(chairmen) == DEPARTMENT_CODES
    assert chairmen["CSE"] == "chairman@example.edu"
    assert chairmen["PHY"] == "chairman.phy@example.edu"
    assert chairmen["CIV"] == appointed.email  # a real chairman is never replaced


async def test_demo_seed_never_gives_a_moved_account_a_second_department(db: AsyncSession) -> None:
    departments = await seeder.seed_organization(db)
    await seeder.seed_demo_users(db, departments, PASSWORD)
    moved = await db.scalar(select(User).where(User.email == "chairman.civ@example.edu"))
    assert moved is not None
    grant = await db.scalar(select(UserRole).where(UserRole.user_id == moved.id))
    assert grant is not None
    await db.delete(grant)
    await db.flush()
    teacher_role = await db.scalar(select(Role.id).where(Role.name == RoleName.TEACHER))
    db.add(UserRole(user_id=moved.id, role_id=teacher_role, department_id=departments["MEC"].id))
    await db.flush()

    await seeder.seed_demo_users(db, departments, PASSWORD)

    grants = await db.scalars(select(UserRole.department_id).where(UserRole.user_id == moved.id))
    assert grants.all() == [departments["MEC"].id]


async def test_cleanup_removes_only_expired_unattached_uploads(db: AsyncSession, app) -> None:
    storage = app.state.storage
    owner = await make_user(db)
    now = datetime.now(UTC)
    for key, expires in (
        ("images/old.png", now - timedelta(hours=1)),
        ("images/new.png", now + timedelta(hours=1)),
    ):
        await storage.put(key, b"x", "image/png")
        db.add(
            Upload(
                owner_id=owner.id,
                object_key=key,
                original_filename="a.png",
                content_type="image/png",
                file_size=1,
                expires_at=expires,
            )
        )
    await db.commit()

    removed = await cleanup_expired_uploads(db, storage)

    assert removed == 1
    assert not await storage.exists("images/old.png")
    assert await storage.exists("images/new.png")
