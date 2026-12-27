"""Silver layer, the lakehouse: typed and checked Delta tables on top of the lake files.

DuckDB reads the raw files; `deltalake` writes the result, which gives the files
transactions, an enforced schema and time travel. A table is written only when its content
changed, so every version is a real change.
"""

import logging
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pyarrow as pa
from deltalake import CommitProperties, DeltaTable, write_deltalake

from pipeline.app_source import TABLES
from pipeline.bronze import CSV_PATTERNS, EVENTS, app_folder, csv_folder

logger = logging.getLogger(__name__)

REJECT = "reject_reason"
# By file name, so name updated files with a date; the text only makes ties predictable.
NEWEST_FILE = "source_file DESC, t::VARCHAR"
STATUSES = (
    *("submitted", "under_review", "approved", "in_progress"),
    *("resolved", "closed", "rejected", "duplicate"),
    "assigned",  # removed from the app (ADR-014) but still in older histories
)
PRIORITIES = ("low", "medium", "high", "critical")
CSV_COLUMNS = {
    "room_register": (
        *("department_code", "building", "room_number", "room_type"),
        *("capacity", "area_sqft", "effective_date"),
    ),
    "work_orders": (
        *("work_order_no", "issue_number", "vendor", "started_on", "completed_on"),
        *("labour_cost", "material_cost", "currency"),
    ),
}


class QualityError(Exception):
    """The application's own data broke a rule: stop instead of publishing doubtful numbers."""


@dataclass(frozen=True)
class SilverTable:
    name: str
    key: tuple[str, ...]
    sql: str
    rules: dict[str, str]  # rule name -> SQL condition a good row satisfies
    # Outside files may contain bad rows: those are set aside instead of failing the run.
    quarantine: bool = False
    # Which of several rows with the same key counts: the first in this order.
    prefer: str = ""


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


SILVER = (
    SilverTable(
        "departments",
        ("department_id",),
        "SELECT id AS department_id, trim(code) AS code, trim(name) AS name, is_active"
        " FROM departments",
        {"has a code": "code <> ''"},
    ),
    SilverTable(
        "rooms",
        ("room_id",),
        """
        SELECT r.id AS room_id, b.department_id, trim(b.name) AS building,
               trim(f.name) AS floor, f.floor_number, trim(r.room_number) AS room_number,
               nullif(trim(r.room_name), '') AS room_name,
               r.is_active AND f.is_active AND b.is_active AS is_active
        FROM rooms r LEFT JOIN floors f ON f.id = r.floor_id
                     LEFT JOIN buildings b ON b.id = f.building_id
        """,
        {"belongs to a department": "department_id IS NOT NULL"},
    ),
    SilverTable(
        "categories",
        ("category_id",),
        "SELECT id AS category_id, trim(name) AS name, is_financial, is_active"
        " FROM issue_categories",
        {"has a name": "name <> ''"},
    ),
    SilverTable("people", ("person",), "SELECT person, role, is_sample FROM people", {}),
    SilverTable(
        "issues",
        ("issue_number",),
        """
        SELECT issue_number, id AS issue_id, department_id, room_id, category_id, reporter,
               priority, status, estimated_cost, requested_budget, duplicate_of, has_media,
               created_at, resolved_at, closed_at
        FROM issues
        """,
        {
            "known priority": _one_of("priority", PRIORITIES),
            "known status": _one_of("status", STATUSES),
            "resolved after it was created": "resolved_at IS NULL OR resolved_at >= created_at",
        },
    ),
    SilverTable(
        "status_changes",
        ("event_id",),
        # The new events, and the known ones of issues that still exist.
        """
        SELECT * FROM new_events
        UNION ALL
        SELECT * FROM known_events
        WHERE event_id NOT IN (SELECT event_id FROM new_events)
          AND issue_number IN (SELECT issue_number FROM issues)
        """,
        {"known status": _one_of("new_status", STATUSES)},
    ),
    SilverTable(
        "room_register",
        ("department_code", "building", "room_number", "effective_date"),
        """
        SELECT trim(department_code) AS department_code, trim(building) AS building,
               trim(room_number) AS room_number, trim(room_type) AS room_type,
               TRY_CAST(capacity AS INTEGER) AS capacity,
               TRY_CAST(area_sqft AS INTEGER) AS area_sqft,
               TRY_CAST(effective_date AS DATE) AS effective_date, source_file
        FROM room_register
        """,
        {
            "names a room": "department_code <> '' AND building <> '' AND room_number <> ''",
            "has a date": "effective_date IS NOT NULL",
            "has a room type": "room_type <> ''",
            "sensible capacity": "capacity BETWEEN 1 AND 2000",
        },
        quarantine=True,
        prefer=NEWEST_FILE,
    ),
    SilverTable(
        "work_orders",
        ("work_order_no",),
        """
        SELECT trim(work_order_no) AS work_order_no, trim(issue_number) AS issue_number,
               trim(vendor) AS vendor, TRY_CAST(started_on AS DATE) AS started_on,
               TRY_CAST(completed_on AS DATE) AS completed_on,
               TRY_CAST(labour_cost AS DECIMAL(12, 2)) AS labour_cost,
               TRY_CAST(material_cost AS DECIMAL(12, 2)) AS material_cost,
               upper(trim(currency)) AS currency, source_file
        FROM work_orders
        """,
        {
            "has a number": "work_order_no <> ''",
            "has a vendor": "vendor <> ''",
            "has a start date": "started_on IS NOT NULL",
            "ends after it starts": "completed_on IS NULL OR completed_on >= started_on",
            "costs are not negative": "labour_cost >= 0 AND material_cost >= 0",
            "in rupees": "currency = 'PKR'",
        },
        quarantine=True,
        prefer=NEWEST_FILE,
    ),
)


def silver_path(lake: Path, table: str) -> Path:
    return lake / "silver" / table


def read_delta(path: Path, version: int | None = None) -> pa.Table:
    """The table's rows, in the order they were written."""
    return DeltaTable(str(path), version=version).to_pyarrow_dataset().to_table()


def known_events(lake: Path) -> pa.Table | None:
    path = silver_path(lake, "status_changes")
    return read_delta(path) if DeltaTable.is_deltatable(str(path)) else None


def _open_bronze(lake: Path, run_id: str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(config={"TimeZone": "UTC"})
    for table in TABLES:
        files = app_folder(lake, table.name, run_id) / "*.parquet"
        con.read_parquet(str(files)).create_view(table.name)
    con.execute(
        "CREATE VIEW new_events AS SELECT id AS event_id, issue_number, actor, old_status,"
        " new_status, changed_at FROM issue_status_history"
    )
    known = known_events(lake)
    if known is not None and (app_folder(lake, EVENTS, run_id) / "increment.parquet").exists():
        con.register("known_events", known)
    else:
        con.execute("CREATE VIEW known_events AS SELECT * FROM new_events LIMIT 0")
    for name in CSV_PATTERNS:
        files = [str(f) for f in sorted(csv_folder(lake, name, run_id).glob("*.csv"))]
        if files:
            con.read_csv(files, header=True, all_varchar=True, filename=True).create_view(
                f"{name}_files"
            )
            con.execute(
                f"CREATE VIEW {name} AS SELECT * EXCLUDE (filename),"  # noqa: S608
                f" parse_filename(filename) AS source_file FROM {name}_files"
            )
        else:
            columns = ", ".join(f"{c} VARCHAR" for c in (*CSV_COLUMNS[name], "source_file"))
            con.execute(f"CREATE TABLE {name} ({columns})")
    return con


def _checked_sql(table: SilverTable) -> str:
    """The table's rows with the first rule each one breaks, or NULL."""
    key = ", ".join(table.key)
    cases = [f"WHEN {column} IS NULL THEN 'missing {column}'" for column in table.key]
    cases += [
        f"WHEN NOT coalesce({condition}, false) THEN 'rule: {name}'"
        for name, condition in table.rules.items()
    ]
    order = f"ORDER BY {table.prefer}" if table.prefer else ""
    # Good rows compete only with good rows: a broken newer row must not hide a valid one.
    return f"""
        WITH ruled AS (SELECT *, CASE {" ".join(cases)} END AS broken FROM ({table.sql})),
        ranked AS (
            SELECT *, row_number() OVER (PARTITION BY {key}, broken IS NULL {order}) AS place
            FROM ruled AS t
        )
        SELECT * EXCLUDE (broken, place),
               CASE WHEN broken IS NOT NULL THEN broken
                    WHEN place > 1 THEN 'another row has the same {key}' END AS {REJECT}
        FROM ranked ORDER BY {key}, place
    """  # noqa: S608


def _write_if_changed(path: Path, data: pa.Table, run_id: str) -> bool:
    """Write a new Delta version, unless the current one already holds the same rows."""
    new_layout = False
    if DeltaTable.is_deltatable(str(path)):
        current = read_delta(path)
        new_layout = current.schema.names != data.schema.names
        if new_layout:
            # Columns come from the SQL above, never from a source, so this is a new release.
            logger.warning("%s: the table's columns changed", path.name)
        elif current.num_rows == data.num_rows and current.equals(data.cast(current.schema)):
            return False
    write_deltalake(
        str(path),
        data,
        mode="overwrite",
        schema_mode="overwrite" if new_layout else None,
        commit_properties=CommitProperties(custom_metadata={"run_id": run_id}),
    )
    return True


def refine(lake: Path, run_id: str) -> dict[str, dict[str, int]]:
    """Build every silver table from one run's raw files. Returns rows kept and set aside."""
    con = _open_bronze(lake, run_id)
    ready: list[tuple[SilverTable, pa.Table, pa.Table]] = []
    try:
        for table in SILVER:
            checked = con.sql(_checked_sql(table)).to_arrow_table()
            con.register("checked", checked)
            hidden = f"{REJECT}, source_file" if table.prefer else REJECT
            good = con.sql(
                f"SELECT * EXCLUDE ({hidden}) FROM checked WHERE {REJECT} IS NULL"  # noqa: S608
            ).to_arrow_table()
            bad = con.sql(
                f"SELECT * FROM checked WHERE {REJECT} IS NOT NULL"  # noqa: S608
            ).to_arrow_table()
            con.unregister("checked")
            if bad.num_rows and not table.quarantine:
                reasons = sorted(set(bad[REJECT].to_pylist()))
                raise QualityError(f"{table.name}: {bad.num_rows} bad rows ({'; '.join(reasons)})")
            ready.append((table, good, bad))
    finally:
        con.close()
    result = {}
    for table, good, bad in ready:  # nothing is written until every table passed
        changed = _write_if_changed(silver_path(lake, table.name), good, run_id)
        if table.quarantine:
            _write_if_changed(lake / "quarantine" / table.name, bad, run_id)
        if bad.num_rows:
            logger.warning("%s: %d rows set aside", table.name, bad.num_rows)
        result[table.name] = {
            "rows": good.num_rows,
            "quarantined": bad.num_rows,
            "new_version": int(changed),
        }
    return result


def history(lake: Path, table: str) -> list[dict]:
    return list(DeltaTable(str(silver_path(lake, table))).history())


def query(lake: Path, sql: str, version: int | None = None) -> duckdb.DuckDBPyRelation:
    """Run SQL over the silver tables, optionally as they were at an earlier version."""
    con = duckdb.connect(config={"TimeZone": "UTC"})
    for table in SILVER:
        path = silver_path(lake, table.name)
        if not DeltaTable.is_deltatable(str(path)):
            continue
        # Tables change at different runs; one with fewer versions stays at its latest.
        older = version is not None and version < DeltaTable(str(path)).version()
        con.register(table.name, read_delta(path, version if older else None))
    return con.sql(sql)
