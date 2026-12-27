"""A small local warehouse with known figures, for the analytics tests and the browser E2E.

Uses the published structure (tests/warehouse_schema.sql) and a login that, like the real
one, is bound by row-level security. Data is written by the local superuser.
"""

import hashlib
import itertools
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import asyncpg
from sqlalchemy import URL, make_url

SCHEMA_FILE = Path(__file__).with_name("warehouse_schema.sql")
READER = "warehouse_test_reader"
LOCAL_HOSTS = {"db", "localhost", "127.0.0.1"}
SETUP_LOCK = 7_172_027
TARGET_DAYS = 7
PRIORITY_KEYS = {"low": 1, "medium": 2, "high": 3, "critical": 4}
STATUSES = (
    (1, "submitted", "Submitted", True),
    (2, "under_review", "Under review", True),
    (3, "approved", "Approved", True),
    (5, "in_progress", "In progress", True),
    (6, "resolved", "Resolved", False),
    (7, "closed", "Closed", False),
    (8, "rejected", "Rejected", False),
    (9, "duplicate", "Duplicate", False),
)
STATUS_KEYS = {status: key for key, status, _, _ in STATUSES}
OPEN = {status for _, status, _, is_open in STATUSES if is_open}
BEGINNING, END = datetime(1900, 1, 1, tzinfo=UTC), datetime(9999, 12, 31, tzinfo=UTC)

REFERENCE_SQL = """
INSERT INTO mart.dim_date
SELECT to_char(d, 'YYYYMMDD')::int, d::date, extract(year FROM d)::int,
    extract(quarter FROM d)::int, extract(month FROM d)::int, to_char(d, 'FMMonth'),
    to_char(d, 'YYYY-MM'), extract(week FROM d)::int, extract(isodow FROM d)::int,
    to_char(d, 'FMDay'), extract(isodow FROM d) >= 6,
    CASE WHEN extract(month FROM d) IN (7, 8, 9) THEN 'Monsoon'
        WHEN extract(month FROM d) IN (10, 11) THEN 'Autumn' ELSE 'Winter' END, 'Term'
FROM generate_series('2025-01-01'::timestamp, '2027-12-31', interval '1 day') d;
INSERT INTO mart.dim_date (date_key, month_name) VALUES (-1, 'Not yet');
INSERT INTO mart.dim_priority VALUES
    (1, 'low', 'Low'), (2, 'medium', 'Medium'), (3, 'high', 'High'), (4, 'critical', 'Critical');
INSERT INTO mart.dim_room (room_key, building, floor, room_number, room_label, room_type,
    capacity_band, is_active, valid_from, valid_to, is_current, version)
VALUES (-1, 'No room', 'No room', 'No room', 'No room', 'No room', 'No room', true,
    '1900-01-01', '9999-12-31', true, 1);
"""


def date_key(day: date | None) -> int:
    return int(day.strftime("%Y%m%d")) if day else -1


def _dsn(url: URL) -> str:
    return url.set(drivername="postgresql").render_as_string(hide_password=False)


async def _ensure_reader(conn: asyncpg.Connection, password: str) -> None:
    # Parallel test runs share the server: create the login once.
    await conn.execute("SELECT pg_advisory_lock($1)", SETUP_LOCK)
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", READER)
        verb = "ALTER" if exists else "CREATE"
        await conn.execute(
            f"{verb} ROLE {READER} LOGIN PASSWORD '{password}'"
            " NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS"
        )
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", SETUP_LOCK)


async def create_warehouse(owner_url: str, database: str) -> tuple[str, str]:
    """Recreate `database`; returns (reader URL for the API, owner DSN for adding data)."""
    owner = make_url(owner_url)
    if owner.host not in LOCAL_HOSTS or not database.endswith("_warehouse"):
        raise RuntimeError("the test warehouse must be a local database named *_warehouse")
    password = hashlib.sha256(f"reader:{owner.password}".encode()).hexdigest()
    conn = await asyncpg.connect(_dsn(owner.set(database="postgres")))
    try:
        await _ensure_reader(conn, password)
        await conn.execute(f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{database}"')
    finally:
        await conn.close()
    target = owner.set(database=database)
    conn = await asyncpg.connect(_dsn(target))
    try:
        await conn.execute(SCHEMA_FILE.read_text())
        await conn.execute(REFERENCE_SQL)
        await conn.executemany(
            "INSERT INTO mart.dim_status VALUES ($1, $2, $3, 'Group', $4)", STATUSES
        )
    finally:
        await conn.close()
    reader = target.set(username=READER, password=password)
    return reader.render_as_string(hide_password=False), _dsn(target)


@dataclass
class WarehouseBuilder:
    """Adds rows. `as_of` is the moment the data was taken; every date is relative to it."""

    conn: asyncpg.Connection
    as_of: datetime
    _numbers: itertools.count = field(default_factory=lambda: itertools.count(1))

    async def clear(self) -> None:
        await self.conn.execute(
            "TRUNCATE mart.fct_issue_lifecycle, mart.fct_open_issue_daily, mart.fct_work_order,"
            " mart.fct_status_transition, mart.dim_department, mart.dim_category,"
            " mart.dim_vendor, mart.meta_refresh, audit.pipeline_run CASCADE;"
            "DELETE FROM mart.dim_room WHERE room_key <> -1"
        )

    async def refresh(self, *, sample: bool = True) -> None:
        await self.conn.execute(
            "INSERT INTO mart.meta_refresh VALUES ('run-1', $1, $2, $3)",
            self.as_of,
            TARGET_DAYS,
            sample,
        )

    async def department(self, department_id: object, code: str, name: str) -> None:
        await self.conn.execute(
            "INSERT INTO mart.dim_department VALUES ($1, $2, $3, $4, true, $5, $6, true, 1)",
            next(self._numbers),
            str(department_id),
            code,
            name,
            BEGINNING,
            END,
        )

    async def category(self, category_id: object, name: str) -> int:
        key = next(self._numbers)
        await self.conn.execute(
            "INSERT INTO mart.dim_category VALUES ($1, $2, $3, false, true)",
            key,
            str(category_id),
            name,
        )
        return key

    async def vendor(self, name: str) -> int:
        key = next(self._numbers)
        await self.conn.execute("INSERT INTO mart.dim_vendor VALUES ($1, $2)", key, name)
        return key

    async def room(
        self,
        room_id: object,
        department_id: object,
        building: str,
        number: str,
        *,
        room_type: str = "Classroom",
        current: bool = True,
    ) -> int:
        key = next(self._numbers)
        await self.conn.execute(
            "INSERT INTO mart.dim_room (room_key, room_id, department_id, building, floor,"
            " room_number, room_label, room_type, capacity, capacity_band, is_active,"
            " valid_from, valid_to, is_current, version)"
            " VALUES ($1, $2, $3, $4, 'Ground', $5, $6, $7, 60, '40 to 79 seats', true,"
            " $8, $9, $10, 1)",
            key,
            str(room_id),
            str(department_id),
            building,
            number,
            f"{building} · {number}",
            room_type,
            BEGINNING,
            END,
            current,
        )
        return key

    async def issue(
        self,
        department_id: object,
        room_key: int,
        category_key: int,
        *,
        reported_days_ago: int,
        status: str = "submitted",
        priority: str = "medium",
        resolved_after: float | None = None,
        reopened: int = 0,
    ) -> str:
        """One issue, plus a daily snapshot row for each day it stayed open."""
        number = f"TST-{next(self._numbers):05d}"
        reported = self.as_of - timedelta(days=reported_days_ago)
        resolved = None if resolved_after is None else reported + timedelta(days=resolved_after)
        is_open = status in OPEN
        keys = (department_id, room_key, category_key, PRIORITY_KEYS[priority])
        await self._lifecycle(number, keys, reported, resolved, status, reopened)
        last_day = self.as_of if is_open else (resolved or reported)
        await self._snapshots(number, keys, reported, last_day, include_last=is_open)
        return number

    async def _lifecycle(self, number, keys, reported, resolved, status, reopened) -> None:
        department_id, room_key, category_key, priority_key = keys
        days = None if resolved is None else (resolved - reported) / timedelta(days=1)
        is_open = status in OPEN
        row = {
            "issue_number": number,
            "issue_id": number,
            "department_id": str(department_id),
            "department_key": 1,
            "room_key": room_key,
            "category_key": category_key,
            "priority_key": priority_key,
            "status_key": STATUS_KEYS[status],
            "reported_date_key": date_key(reported),
            "resolved_date_key": date_key(resolved),
            "issue_count": 1,
            "open_count": int(is_open),
            "delayed_count": int(is_open and self.as_of - reported > timedelta(days=TARGET_DAYS)),
            "resolved_count": int(resolved is not None),
            "on_time_count": int(days is not None and days <= TARGET_DAYS),
            "rejected_count": int(status == "rejected"),
            "reopen_count": reopened,
            "resolution_days": days,
            "hours_waiting": 24 if days is not None else None,
            "hours_repair": 48 if days is not None else None,
            "reported_at": reported,
        }
        await self._insert("mart.fct_issue_lifecycle", [row])

    async def _snapshots(self, number, keys, reported, last_day, *, include_last: bool) -> None:
        department_id, room_key, category_key, priority_key = keys
        count = (last_day.date() - reported.date()).days + int(include_last)
        rows = [
            {
                "date_key": date_key(reported + timedelta(days=age)),
                "issue_number": number,
                "department_id": str(department_id),
                "room_key": room_key,
                "category_key": category_key,
                "priority_key": priority_key,
                "status_key": 1,
                "open_count": 1,
                "delayed_count": int(age > TARGET_DAYS),
                "age_days": age,
            }
            for age in range(count)
        ]
        await self._insert("mart.fct_open_issue_daily", rows)

    async def work_order(
        self,
        issue_number: str,
        department_id: object,
        room_key: int,
        category_key: int,
        vendor_key: int,
        *,
        started_days_ago: int,
        labour: int,
        material: int,
    ) -> None:
        started = self.as_of - timedelta(days=started_days_ago)
        row = {
            "work_order_no": f"WO-{next(self._numbers)}",
            "issue_number": issue_number,
            "department_id": str(department_id),
            "room_key": room_key,
            "category_key": category_key,
            "vendor_key": vendor_key,
            "started_date_key": date_key(started),
            "completed_date_key": -1,
            "work_order_count": 1,
            "labour_cost": labour,
            "material_cost": material,
            "total_cost": labour + material,
        }
        await self._insert("mart.fct_work_order", [row])

    async def pipeline_run(self, run_id: str, status: str, error: str | None = None) -> None:
        await self.conn.execute(
            "INSERT INTO audit.pipeline_run VALUES ($1, $2, $3, $4, $5)",
            run_id,
            self.as_of,
            self.as_of + timedelta(seconds=40),
            status,
            error,
        )
        await self._insert(
            "audit.run_step",
            [
                {
                    "run_id": run_id,
                    "position": 1,
                    "layer": "bronze",
                    "name": "app/issues",
                    "rows": 10,
                    "quarantined": 0,
                    "seconds": 1,
                }
            ],
        )
        await self._insert(
            "audit.test_result",
            [
                {"run_id": run_id, "name": "unique_issue", "status": "pass", "failures": 0},
                {"run_id": run_id, "name": "not_null_room", "status": "fail", "failures": 2},
            ],
        )

    async def _insert(self, table: str, rows: Sequence[dict]) -> None:
        if not rows:
            return
        columns = list(rows[0])
        values = ", ".join(f"${i}" for i in range(1, len(columns) + 1))
        # Table and column names are constants in this file.
        statement = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({values})"  # noqa: S608
        await self.conn.executemany(statement, [tuple(r.values()) for r in rows])
