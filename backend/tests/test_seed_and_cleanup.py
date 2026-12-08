from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Department, IssueCategory, Room, Upload, User
from app.seed import initial_data, seeder
from app.services.upload_service import cleanup_expired_uploads
from tests.factories import make_user


async def test_seed_is_idempotent_and_data_driven(db: AsyncSession) -> None:
    for _ in range(2):
        dept = await seeder.seed_organization(db)
        await seeder.seed_categories(db)
        await seeder.seed_admin(db, "Admin@Example.edu", "long-enough-password")
        await db.commit()

    expected_rooms = sum(len(rooms) for _, _, rooms in initial_data.FLOORS)
    assert await db.scalar(select(func.count()).select_from(Department)) == 1
    assert await db.scalar(select(func.count()).select_from(Room)) == expected_rooms == 12
    assert await db.scalar(select(func.count()).select_from(IssueCategory)) == 8
    assert await db.scalar(select(func.count()).select_from(User)) == 1
    financial = await db.scalar(select(IssueCategory).where(IssueCategory.is_financial.is_(True)))
    assert financial.name == "Financial"
    cleanliness = await db.scalar(select(IssueCategory).where(IssueCategory.name == "Cleanliness"))
    assert cleanliness.template_title and cleanliness.template_description
    assert dept.code == "CSE"
    assert dept.email_domains == ["uet.edu.pk", "student.uet.edu.pk"]
    rooms = (await db.scalars(select(Room.room_number))).all()
    assert sorted(rooms, key=lambda r: int(r[1:])) == [f"N{i}" for i in range(1, 13)]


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
