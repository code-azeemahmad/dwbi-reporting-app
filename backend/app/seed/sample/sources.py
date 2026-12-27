"""CSV files standing in for two other university systems (sample data).

- room register: room type and capacity, in two dated versions so that history is visible
- work orders: who repaired what, and the cost

Every value is derived from the room or issue it describes, so exporting again gives the
same files.
"""

import csv
import random
from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Building,
    Department,
    Floor,
    Issue,
    IssueCategory,
    IssueStatusHistory,
    Room,
)
from app.models.enums import IssueStatus
from app.seed.sample import profiles as p
from app.seed.sample.generator import CAMPUS_TIME
from app.seed.sample.loader import SampleDataError, sample_user_ids

REGISTER_FIELDS = (
    *("department_code", "building", "room_number", "room_type"),
    *("capacity", "area_sqft", "effective_date"),
)
WORK_ORDER_FIELDS = (
    *("work_order_no", "issue_number", "vendor", "started_on", "completed_on"),
    *("labour_cost", "material_cost", "currency"),
)
CAPACITIES = {"Classroom": (40, 50, 60, 80), "Lecture Theatre": (100, 120, 150), "Lab": (30, 40)}
SQFT_PER_SEAT = 14
CHANGED_ROOMS = 0.1  # share of rooms altered between the two register versions
SECOND_VERSION_AFTER_DAYS = 330


def _rng(*key: object) -> random.Random:
    return random.Random(":".join(map(str, key)))  # noqa: S311 (sample data, not security)


def _write(path: Path, fields: Sequence[str], rows: Sequence[Sequence[object]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        writer.writerows(rows)
    return path


def _room_details(code: str, building: str, room: str, *, updated: bool) -> tuple[str, int, int]:
    """(type, capacity, area) of a room, before or after the second version."""
    rng = _rng("room", code, building, room)
    if "lab" in f"{building} {room}".lower():
        kind = "Lab"
    elif "theatre" in building.lower():
        kind = "Lecture Theatre"
    else:
        kind = rng.choices(["Classroom", "Lecture Theatre", "Lab"], [6, 2, 2])[0]
    capacity = rng.choice(CAPACITIES[kind])
    area = capacity * SQFT_PER_SEAT
    if rng.random() < CHANGED_ROOMS and updated:
        # Some rooms become labs; the others get more seats in the same space.
        kind, capacity = ("Lab", 25) if rng.random() < 0.4 else (kind, capacity + 10)
    return kind, capacity, area


def _remove_registers(directory: Path) -> None:
    """Versions left from an earlier sample would look like changes to the rooms."""
    for outdated in directory.glob("room_register_*.csv"):
        outdated.unlink()


async def _export_registers(db: AsyncSession, directory: Path) -> list[Path]:
    # Dated from the data, not from today: exporting later must not add another version.
    first_issue = await db.scalar(
        select(func.min(Issue.created_at)).where(Issue.created_by.in_(sample_user_ids()))
    )
    if first_issue is None:
        raise SampleDataError("There is no sample data; run seed-sample first")
    rooms = (
        await db.execute(
            select(Department.code, Building.name, Room.room_number)
            .join(Building, Building.department_id == Department.id)
            .join(Floor, Floor.building_id == Building.id)
            .join(Room, Room.floor_id == Floor.id)
            .order_by(Department.code, Building.name, Floor.floor_number, Room.room_number)
        )
    ).all()
    _remove_registers(directory)
    start = first_issue.astimezone(CAMPUS_TIME).date()
    paths = []
    for updated, day in ((False, start), (True, start + timedelta(SECOND_VERSION_AFTER_DAYS))):
        rows = [[*room, *_room_details(*room, updated=updated), day.isoformat()] for room in rooms]
        paths.append(
            _write(directory / f"room_register_{day.isoformat()}.csv", REGISTER_FIELDS, rows)
        )
    return paths


def _cost(rng: random.Random, typical: int) -> int:
    return max(100, round(typical * rng.lognormvariate(0, 0.5), -2))


async def _export_work_orders(db: AsyncSession, directory: Path) -> Path:
    """One order each time work started on a sample issue; a reopened issue has several."""
    events = await db.execute(
        select(
            Issue.issue_number,
            IssueCategory.name,
            IssueStatusHistory.new_status,
            IssueStatusHistory.created_at,
        )
        .join(Issue, Issue.id == IssueStatusHistory.issue_id)
        .join(IssueCategory, IssueCategory.id == Issue.category_id)
        .where(
            Issue.created_by.in_(sample_user_ids()),
            IssueStatusHistory.new_status.in_([IssueStatus.IN_PROGRESS, IssueStatus.RESOLVED]),
        )
        .order_by(Issue.issue_number, IssueStatusHistory.created_at)
    )
    rows: list[list[object]] = []
    for number, category, status, at in events:
        day = at.astimezone(CAMPUS_TIME).date().isoformat()
        if status == IssueStatus.RESOLVED:
            rows[-1][4] = day  # finishes the order opened by the previous event
            continue
        visit = 1 + sum(1 for row in rows[-3:] if row[1] == number)
        rng = _rng("order", number, visit)
        profile = p.CATEGORY_PROFILES.get(category, p.DEFAULT_PROFILE)
        rows.append(
            [
                f"WO-{number}-{visit}",
                number,
                rng.choice(profile.vendors),
                day,
                "",
                _cost(rng, profile.labour),
                _cost(rng, profile.material),
                "PKR",
            ]
        )
    return _write(directory / "work_orders.csv", WORK_ORDER_FIELDS, rows)


async def export_sources(db: AsyncSession, directory: Path) -> list[Path]:
    """Write the files to an existing directory, replacing earlier copies."""
    return [
        *await _export_registers(db, directory),
        await _export_work_orders(db, directory),
    ]
