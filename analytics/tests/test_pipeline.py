"""The whole pipeline, run several times against a source that changes in between.

The tests share one warehouse and build on each other, in order.
"""

import psycopg2
import pyarrow.dataset as ds
import pytest
from psycopg2.extensions import make_dsn

from pipeline import bronze, dbt, silver, warehouse
from pipeline.config import READER_ROLE, Config
from pipeline.run import run

ALPHA = "d0000000-0000-0000-0000-000000000001"
BETA = "d0000000-0000-0000-0000-000000000002"
REGISTER = "department_code,building,room_number,room_type,capacity,area_sqft,effective_date\n"
ORDERS = (
    "work_order_no,issue_number,vendor,started_on,completed_on,labour_cost,material_cost,currency\n"
)

WORK_ORDERS = """
    SELECT work_order_no, vendor_name, total_cost::float
    FROM mart.fct_work_order JOIN mart.dim_vendor USING (vendor_key) ORDER BY 1
"""


def rows(config: Config, sql: str) -> list[tuple]:
    with warehouse.connect(config.etl_dsn) as conn, conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def change_source(config: Config, sql: str) -> None:
    with warehouse.connect(config.source_url) as conn, conn.cursor() as cur:
        cur.execute(sql)


def vault_counts(config: Config) -> dict[str, int]:
    tables = rows(
        config,
        "SELECT tablename FROM pg_tables WHERE schemaname = 'vault'"
        " AND (tablename ~ '^(hub|link|sat|eff)_')",
    )
    return {t: rows(config, f"SELECT count(*) FROM vault.{t}")[0][0] for (t,) in tables}  # noqa: S608


@pytest.fixture(scope="module")
def first_run(config: Config) -> str:
    (config.csv_sources / "room_register_2020-01-01.csv").write_text(
        REGISTER
        + "AAA,Alpha Block,101,Classroom,50,700,2020-01-01\n"
        + "BBB,Beta Block,201,Lab,30,400,2020-01-01\n"
        + "BBB,Beta Block,201,Lab,not a number,400,2020-02-01\n"
    )
    (config.csv_sources / "work_orders.csv").write_text(
        ORDERS
        + "WO-1,AAA-1,Works Department,2026-01-01,2026-01-03,1000,2500.50,PKR\n"
        + "WO-2,AAA-1,Works Department,2026-01-05,2026-01-02,1000,100,PKR\n"
    )
    return run(config)


def test_private_data_never_reaches_the_lake(config: Config, first_run: str) -> None:
    files = list((config.lake / "bronze" / "app").rglob("*.parquet"))
    assert len(files) == 8
    for file in files:
        text = str(ds.dataset(file).to_table().to_pylist())
        assert "PRIVATE" not in text, file
        # People's ids are pseudonymised, not just renamed.
        assert "e0000000-0000-0000-0000-" not in text, file


def test_bad_csv_rows_are_set_aside(config: Config, first_run: str) -> None:
    quarantined = rows(
        config,
        "SELECT name, quarantined FROM audit.run_step WHERE layer = 'silver' AND quarantined > 0",
    )
    assert sorted(quarantined) == [("room_register", 1), ("work_orders", 1)]
    assert rows(config, "SELECT count(*) FROM mart.fct_work_order") == [(1,)]


def test_star_schema_measures(config: Config, first_run: str) -> None:
    facts = dict(
        (number, values)
        for number, *values in rows(
            config,
            """
            SELECT issue_number, open_count, delayed_count, resolved_count, on_time_count,
                   rejected_count, reopen_count, room_key, round(resolution_days, 1)::float
            FROM mart.fct_issue_lifecycle
            """,
        )
    )
    assert facts["AAA-1"][:6] == [0, 0, 1, 0, 0, 1] and facts["AAA-1"][7] == 10.0
    assert facts["AAA-2"][:6] == [1, 1, 0, 0, 0, 0]
    assert facts["AAA-3"][:7] == [1, 0, 0, 0, 0, 0, -1]
    assert facts["BBB-1"][:6] == [0, 0, 0, 0, 1, 0]
    # Waiting for the officer is waiting to start: 6 hours the first time, two days the second.
    assert rows(
        config,
        "SELECT hours_approved::float, approved_date_key = to_char("
        "(now() - interval '34 days') AT TIME ZONE 'Asia/Karachi', 'YYYYMMDD')::int"
        " FROM mart.fct_issue_lifecycle WHERE issue_number = 'AAA-1'",
    ) == [(54.0, True)]
    # Both repairs count: 12 hours the first time, two days the second.
    [(repair,)] = rows(
        config,
        "SELECT hours_repair::float FROM mart.fct_issue_lifecycle WHERE issue_number = 'AAA-1'",
    )
    assert repair == pytest.approx(60)


def test_daily_snapshot_has_a_row_for_each_open_day(config: Config, first_run: str) -> None:
    counts = dict(
        rows(config, "SELECT issue_number, count(*) FROM mart.fct_open_issue_daily GROUP BY 1")
    )
    # Open 2 days, fixed for 3, then open 5 more; the day an issue is fixed does not count.
    assert counts == {"AAA-1": 7, "AAA-2": 21, "AAA-3": 1, "BBB-1": 1}


def _as_reader(config: Config, scope: str | None, department: str = "") -> set[str]:
    dsn = make_dsn(
        host=config.warehouse_host,
        port=config.warehouse_port,
        dbname=config.warehouse_db,
        user=READER_ROLE,
        password=config.reader_password,
    )
    with warehouse.connect(dsn) as conn, conn.cursor() as cur:
        if scope:
            cur.execute("SELECT set_config('app.scope', %s, true)", (scope,))
            cur.execute("SELECT set_config('app.department_id', %s, true)", (department,))
        seen = set()
        for table in ("dim_department", "dim_room", "fct_issue_lifecycle", "fct_status_transition"):
            cur.execute(f"SELECT DISTINCT department_id FROM mart.{table}")  # noqa: S608
            seen |= {d for (d,) in cur.fetchall() if d}
        return seen


def test_row_level_security_limits_the_readers_department(config: Config, first_run: str) -> None:
    assert _as_reader(config, None) == set()
    assert _as_reader(config, "department", ALPHA) == {ALPHA}
    assert _as_reader(config, "department", "") == set()
    assert _as_reader(config, "university") == {ALPHA, BETA}


def test_the_reader_cannot_write_or_see_the_vault(config: Config, first_run: str) -> None:
    for statement in (
        "SELECT * FROM vault.hub_issue",
        "SELECT * FROM raw.issues",
        "SET default_transaction_read_only = off; DELETE FROM mart.dim_room",
    ):
        dsn = make_dsn(config.etl_dsn, user=READER_ROLE, password=config.reader_password)
        with pytest.raises(psycopg2.Error), warehouse.connect(dsn) as conn, conn.cursor() as cur:
            cur.execute(statement)


def test_running_again_adds_nothing(config: Config, first_run: str) -> None:
    before = vault_counts(config)
    versions = {t.name: len(silver.history(config.lake, t.name)) for t in silver.SILVER}

    run(config)

    assert vault_counts(config) == before
    assert {t.name: len(silver.history(config.lake, t.name)) for t in silver.SILVER} == versions
    assert len(list((config.lake / "bronze" / "app" / "issues").iterdir())) == 2


def test_only_new_events_are_fetched_when_the_total_adds_up(config: Config, first_run: str) -> None:
    known = silver.known_events(config.lake)
    assert known.num_rows == 17

    copied = bronze.ingest(config, "increment", known).counts

    assert copied[f"app/{bronze.EVENTS}"] == 1  # the last day only
    # One known event is missing from our copy: fetch everything again.
    copied = bronze.ingest(config, "incomplete", known.slice(1)).counts
    assert copied[f"app/{bronze.EVENTS}"] == 17
    for name in ("increment", "incomplete"):
        silver.refine(config.lake, name)
        assert silver.known_events(config.lake).equals(known)


def test_changes_become_history(config: Config, first_run: str) -> None:
    change_source(
        config,
        """
        UPDATE dwbi_project.rooms SET room_name = 'Seminar Room' WHERE room_number = '101';
        DELETE FROM dwbi_project.issue_status_history
            WHERE issue_id = '10000000-0000-0000-0000-000000000004';
        DELETE FROM dwbi_project.issues WHERE issue_number = 'BBB-1';
        """,
    )
    (config.csv_sources / "room_register_2020-06-01.csv").write_text(
        REGISTER
        + "AAA,Alpha Block,101,Classroom,50,700,2020-06-01\n"  # unchanged
        + "BBB,Beta Block,201,Lab,45,400,2020-06-01\n"
    )
    (config.csv_sources / "room_register_2020-01-01.csv").write_text(
        REGISTER
        + "AAA,Alpha Block,101,Classroom,50,700,2020-01-01\n"
        + "BBB,Beta Block,201,Lab,35,400,2020-01-01\n"  # corrected from 30
    )
    # A newer file corrects the vendor of WO-1, breaks WO-1 once more, and adds WO-3.
    (config.csv_sources / "work_orders_2026-02.csv").write_text(
        ORDERS
        + "WO-1,AAA-1,Private Contractor,2026-01-01,2026-01-03,1000,2500.50,PKR\n"
        + "WO-1,AAA-1,Private Contractor,2026-01-01,2026-01-03,-5,2500.50,PKR\n"
        + "WO-3,AAA-2,Works Department,2026-01-01,,700,0,PKR\n"
    )

    run(config)

    assert rows(config, WORK_ORDERS) == [
        ("WO-1", "Private Contractor", 3500.5),
        ("WO-3", "Works Department", 700.0),
    ]
    assert rows(
        config, "SELECT version, room_name FROM mart.dim_room WHERE room_number = '101' ORDER BY 1"
    ) == [(1, None), (2, "Seminar Room")]
    assert rows(
        config,
        "SELECT capacity, valid_from::date::text, is_current FROM mart.dim_room"
        " WHERE room_number = '201' ORDER BY version",
    ) == [(35, "1900-01-01", False), (45, "2020-05-31", True)]  # midnight in Lahore, in UTC
    # Gone from the star schema, but the vault remembers it.
    assert rows(config, "SELECT count(*) FROM mart.fct_issue_lifecycle") == [(3,)]
    assert rows(
        config,
        "SELECT is_deleted FROM vault.sat_issue_app JOIN vault.hub_issue USING (issue_hk)"
        " WHERE issue_number = 'BBB-1' ORDER BY sat_issue_app.load_date",
    ) == [(False,), (True,)]


def test_corrections_can_be_undone(config: Config, first_run: str) -> None:
    (config.csv_sources / "room_register_2020-01-01.csv").write_text(
        REGISTER + "BBB,Beta Block,201,Lab,30,400,2020-01-01\n"
    )
    (config.csv_sources / "work_orders_2026-02.csv").unlink()
    change_source(
        config,
        """
        DELETE FROM dwbi_project.issue_status_history h USING dwbi_project.issues i
            WHERE i.id = h.issue_id AND i.issue_number = 'AAA-2' AND h.new_status = 'under_review';
        UPDATE dwbi_project.issues SET status = 'submitted' WHERE issue_number = 'AAA-2';
        """,
    )

    run(config)

    assert rows(config, WORK_ORDERS) == [("WO-1", "Works Department", 3500.5)]
    assert rows(
        config, "SELECT capacity FROM mart.dim_room WHERE room_number = '201' ORDER BY version"
    ) == [(30,), (45,)]
    assert rows(
        config, "SELECT count(*) FROM mart.fct_status_transition WHERE issue_number = 'AAA-2'"
    ) == [(1,)]


def test_time_travel_shows_the_earlier_table(config: Config, first_run: str) -> None:
    count = "SELECT count(*) FROM issues"
    assert silver.query(config.lake, count, version=0).fetchall() == [(4,)]
    assert silver.query(config.lake, count).fetchall() == [(3,)]


def test_a_failed_test_keeps_the_published_data(config: Config, first_run: str) -> None:
    published = rows(config, "SELECT run_id FROM mart.meta_refresh")
    # The issue says "closed" but its history does not: something is wrong with the data.
    change_source(
        config, "UPDATE dwbi_project.issues SET status = 'closed' WHERE issue_number = 'AAA-2'"
    )

    with pytest.raises(dbt.DbtError, match="history_ends_in_the_current_status"):
        run(config)

    assert rows(config, "SELECT run_id FROM mart.meta_refresh") == published
    [(status, error)] = rows(
        config, "SELECT status, error FROM audit.pipeline_run ORDER BY started_at DESC LIMIT 1"
    )
    assert status == "failed" and "not published" in error


def test_impossible_application_data_stops_the_run(config: Config, first_run: str) -> None:
    change_source(
        config, "UPDATE dwbi_project.issues SET priority = 'odd' WHERE issue_number = 'AAA-3'"
    )

    with pytest.raises(silver.QualityError, match="known priority"):
        run(config)
