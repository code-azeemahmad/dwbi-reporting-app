"""What is read from the application's database.

This is an allowlist: a column that is not named here never leaves the application. Names,
emails, passwords, titles, descriptions, comments and reasons are left out on purpose, and
people are replaced by a keyed hash before anything is written to the lake.
"""

import hashlib
import hmac
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime

import psycopg2
import pyarrow as pa

TEXT, BOOL, INT = pa.string(), pa.bool_(), pa.int32()
TIME = pa.timestamp("us", tz="UTC")
MONEY = pa.decimal128(12, 2)
CONNECT_TIMEOUT_SECONDS = 30
STATEMENT_TIMEOUT_MS = 120_000


@dataclass(frozen=True)
class SourceTable:
    name: str
    sql: str
    columns: dict[str, pa.DataType]
    people: frozenset[str] = field(default_factory=frozenset)  # columns to pseudonymise

    @property
    def schema(self) -> pa.Schema:
        return pa.schema(list(self.columns.items()))


TABLES = (
    SourceTable(
        "departments",
        "SELECT id::text, code, name, is_active FROM dwbi_project.departments",
        {"id": TEXT, "code": TEXT, "name": TEXT, "is_active": BOOL},
    ),
    SourceTable(
        "buildings",
        "SELECT id::text, department_id::text, name, is_active FROM dwbi_project.buildings",
        {"id": TEXT, "department_id": TEXT, "name": TEXT, "is_active": BOOL},
    ),
    SourceTable(
        "floors",
        "SELECT id::text, building_id::text, name, floor_number, is_active"
        " FROM dwbi_project.floors",
        {"id": TEXT, "building_id": TEXT, "name": TEXT, "floor_number": INT, "is_active": BOOL},
    ),
    SourceTable(
        "rooms",
        "SELECT id::text, floor_id::text, room_number, room_name, is_active"
        " FROM dwbi_project.rooms",
        {"id": TEXT, "floor_id": TEXT, "room_number": TEXT, "room_name": TEXT, "is_active": BOOL},
    ),
    SourceTable(
        "issue_categories",
        "SELECT id::text, name, is_financial, is_active FROM dwbi_project.issue_categories",
        {"id": TEXT, "name": TEXT, "is_financial": BOOL, "is_active": BOOL},
    ),
    SourceTable(
        "people",
        # Everyone who reported an issue or changed a status; nobody else is needed.
        """
        SELECT u.id::text AS person,
               coalesce((SELECT min(r.name) FROM dwbi_project.user_roles ur
                         JOIN dwbi_project.roles r ON r.id = ur.role_id
                         WHERE ur.user_id = u.id), 'none') AS role,
               u.email LIKE '%@sample.invalid' AS is_sample
        FROM dwbi_project.users u
        WHERE EXISTS (SELECT 1 FROM dwbi_project.issues i WHERE i.created_by = u.id)
           OR EXISTS (SELECT 1 FROM dwbi_project.issue_status_history h WHERE h.changed_by = u.id)
        """,
        {"person": TEXT, "role": TEXT, "is_sample": BOOL},
        frozenset({"person"}),
    ),
    SourceTable(
        "issues",
        """
        SELECT i.id::text, i.issue_number, i.department_id::text, i.room_id::text,
               i.category_id::text, i.created_by::text AS reporter, i.priority, i.status,
               i.estimated_cost, i.requested_budget, d.issue_number AS duplicate_of,
               EXISTS (SELECT 1 FROM dwbi_project.issue_images m WHERE m.issue_id = i.id)
                 AS has_media,
               i.created_at, i.resolved_at, i.closed_at
        FROM dwbi_project.issues i
        LEFT JOIN dwbi_project.issues d ON d.id = i.duplicate_of_id
        """,
        {
            **dict.fromkeys(("id", "issue_number", "department_id", "room_id"), TEXT),
            **dict.fromkeys(("category_id", "reporter", "priority", "status"), TEXT),
            **{"estimated_cost": MONEY, "requested_budget": MONEY, "duplicate_of": TEXT},
            **{"has_media": BOOL, "created_at": TIME, "resolved_at": TIME, "closed_at": TIME},
        },
        frozenset({"reporter"}),
    ),
    SourceTable(
        "issue_status_history",
        """
        SELECT h.id::text, i.issue_number, h.changed_by::text AS actor, h.old_status,
               h.new_status, h.created_at AS changed_at
        FROM dwbi_project.issue_status_history h
        JOIN dwbi_project.issues i ON i.id = h.issue_id
        """,
        {
            **dict.fromkeys(("id", "issue_number", "actor", "old_status", "new_status"), TEXT),
            "changed_at": TIME,
        },
        frozenset({"actor"}),
    ),
)


def pseudonym(value: str, key: str) -> str:
    """The same person always gets the same value; it cannot be reversed without the key."""
    return hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()[:32]


@contextmanager
def snapshot(url: str) -> Iterator[psycopg2.extensions.connection]:
    """A read-only connection that sees every table as of one moment."""
    conn = psycopg2.connect(
        url,
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
        options=f"-c statement_timeout={STATEMENT_TIMEOUT_MS} -c timezone=UTC",
    )
    try:
        conn.set_session(isolation_level="REPEATABLE READ", readonly=True)
        yield conn
    finally:
        conn.rollback()
        conn.close()


def snapshot_time(conn) -> datetime:
    """When the snapshot was taken, by the source's own clock."""
    with conn.cursor() as cur:
        cur.execute("SELECT now()")
        return cur.fetchone()[0]


def count_events(conn) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM dwbi_project.issue_status_history")
        return cur.fetchone()[0]


def read_table(conn, table: SourceTable, hash_key: str, since: datetime | None = None) -> pa.Table:
    """All rows, or for the append-only event table only those from `since` on."""
    with conn.cursor() as cur:
        if since is None:
            cur.execute(table.sql)
        else:
            cur.execute(f"{table.sql} WHERE h.created_at >= %s", (since,))
        rows = cur.fetchall()
    columns = list(zip(*rows, strict=True)) or [()] * len(table.columns)
    arrays = []
    for (name, kind), values in zip(table.columns.items(), columns, strict=True):
        if name in table.people:
            values = [pseudonym(v, hash_key) for v in values]
        arrays.append(pa.array(values, type=kind))
    return pa.Table.from_arrays(arrays, schema=table.schema)
