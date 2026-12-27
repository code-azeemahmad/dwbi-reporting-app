"""Analytics API: who may see what, and figures that can be checked by hand."""

import csv
import io
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import make_url, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.models import Role, UserRole
from app.models.enums import RoleName
from tests.conftest import LoginAs, running_app
from tests.factories import make_location, make_user
from tests.issue_helpers import Dept, make_dept
from tests.warehouse import WarehouseBuilder, create_warehouse

API = "/api/v1/analytics"
AS_OF = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)  # a Sunday
SHARED = ("overview", "classrooms", "problems", "performance", "costs", "filters")
ADMIN_ONLY = ("departments", "pipeline")


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def warehouse_urls(test_database_url: str) -> tuple[str, str]:
    name = f"{make_url(test_database_url).database}_warehouse"
    return await create_warehouse(test_database_url, name)


@pytest.fixture
async def app(
    test_database_url: str, warehouse_urls: tuple[str, str], tmp_path: Path
) -> AsyncIterator[FastAPI]:
    async with running_app(
        test_database_url, tmp_path, warehouse_database_url=warehouse_urls[0]
    ) as application:
        yield application


@pytest.fixture
async def builder(warehouse_urls: tuple[str, str]) -> AsyncIterator[WarehouseBuilder]:
    conn = await asyncpg.connect(warehouse_urls[1])
    build = WarehouseBuilder(conn, AS_OF)
    await build.clear()
    yield build
    await conn.close()


@dataclass
class World:
    a: Dept
    b: Dept
    chairman: AsyncClient
    admin: AsyncClient
    plumbing: str
    wiring: str


@pytest.fixture
async def world(db: AsyncSession, login_as: LoginAs, builder: WarehouseBuilder) -> World:
    """Department A: 5 issues in 2 rooms (one without a room). Department B: 1 issue."""
    a, b = await make_dept(db), await make_dept(db)
    dept_a, dept_b = a.loc.department.id, b.loc.department.id
    plumbing, wiring = str(uuid.uuid4()), str(uuid.uuid4())
    await builder.refresh()
    await builder.department(dept_a, "AAA", "Department A")
    await builder.department(dept_b, "BBB", "Department B")
    pipes, wires = (
        await builder.category(plumbing, "Plumbing"),
        await builder.category(wiring, "Wiring"),
    )
    lab_id = uuid.uuid4()
    # The lab was a classroom when its issue was reported (a type 2 change).
    old_lab = await builder.room(lab_id, dept_a, "Main", "Lab 1", current=False)
    await builder.room(lab_id, dept_a, "Main", "Lab 1", room_type="Lab")
    r101 = await builder.room(uuid.uuid4(), dept_a, "Main", "101")
    b1 = await builder.room(uuid.uuid4(), dept_b, "Annex", "B1")

    done = await builder.issue(
        dept_a, r101, pipes, reported_days_ago=40, status="closed", resolved_after=4
    )
    await builder.issue(
        dept_a,
        r101,
        pipes,
        reported_days_ago=30,
        status="resolved",
        resolved_after=10,
        priority="high",
        reopened=1,
    )
    await builder.issue(dept_a, r101, wires, reported_days_ago=10, priority="critical")
    await builder.issue(dept_a, old_lab, wires, reported_days_ago=2)
    await builder.issue(dept_a, -1, wires, reported_days_ago=60, status="rejected")
    other = await builder.issue(
        dept_b, b1, pipes, reported_days_ago=20, status="resolved", resolved_after=2
    )
    fixer, electric = await builder.vendor("Fixer"), await builder.vendor("Electric")
    await builder.work_order(
        done, dept_a, r101, pipes, fixer, started_days_ago=38, labour=100, material=50
    )
    await builder.work_order(
        other, dept_b, b1, pipes, electric, started_days_ago=19, labour=900, material=100
    )
    return World(
        a=a,
        b=b,
        chairman=await login_as(a.chairman),
        admin=await login_as(await make_user(db, (RoleName.SYSTEM_ADMIN, None))),
        plumbing=plumbing,
        wiring=wiring,
    )


async def get(client: AsyncClient, path: str, **params: object) -> dict:
    response = await client.get(f"{API}/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def rows(report: dict, table: str) -> dict[str, dict]:
    return {r["label"]: r["values"] for r in report["tables"][table]["rows"]}


# Access ------------------------------------------------------------------------------


@pytest.mark.parametrize("path", [*SHARED, *ADMIN_ONLY, "export/by_category"])
async def test_requires_sign_in(anon: AsyncClient, path: str) -> None:
    assert (await anon.get(f"{API}/{path}")).status_code == 401


@pytest.mark.parametrize("path", [*SHARED, *ADMIN_ONLY, "export/by_category"])
async def test_teachers_have_no_analytics(world: World, login_as: LoginAs, path: str) -> None:
    teacher = await login_as(world.a.teacher)

    response = await teacher.get(f"{API}/{path}")

    assert response.status_code == 403


@pytest.mark.parametrize("path", SHARED)
async def test_chairman_and_admin_can_open_shared_reports(world: World, path: str) -> None:
    await get(world.chairman, path)
    await get(world.admin, path)


@pytest.mark.parametrize("path", [*ADMIN_ONLY, "export/by_department"])
async def test_university_reports_are_for_the_administrator(world: World, path: str) -> None:
    assert (await world.chairman.get(f"{API}/{path}")).status_code == 403
    assert (await world.admin.get(f"{API}/{path}")).status_code == 200


@pytest.mark.parametrize("path", [*SHARED, "export/by_category"])
async def test_chairman_cannot_ask_for_another_department(world: World, path: str) -> None:
    params = {"department_id": str(world.b.loc.department.id)}

    response = await world.chairman.get(f"{API}/{path}", params=params)

    assert response.status_code == 403


async def test_chairman_sees_only_their_own_department_everywhere(world: World) -> None:
    for path in SHARED:
        body = (await world.chairman.get(f"{API}/{path}")).text
        for foreign in ("Department B", "Annex", "Electric", str(world.b.loc.department.id)):
            assert foreign not in body, f"{foreign} leaked through {path}"


async def test_chairman_of_two_departments_sees_one_at_a_time(
    world: World, db: AsyncSession, login_as: LoginAs
) -> None:
    spare = (await make_location(db)).department.id  # has no chairman and no issues
    own = world.b.loc.department.id
    role_id = select(Role.id).where(Role.name == RoleName.CHAIRMAN).scalar_subquery()
    db.add(UserRole(user_id=world.b.chairman.id, role_id=role_id, department_id=spare))
    await db.commit()
    client = await login_as(world.b.chairman)

    default = await get(client, "overview")
    chosen = await get(client, "overview", department_id=str(own))

    assert default["meta"]["department_id"] == min(str(own), str(spare))
    assert chosen["totals"]["values"]["issues"] == 1


async def test_warehouse_login_is_limited_even_without_the_api(
    world: World, warehouse_urls: tuple[str, str]
) -> None:
    """Row-level security: the second check, should the API ever forget the first."""
    engine = create_async_engine(warehouse_urls[0])
    count = text("SELECT count(*) FROM mart.fct_issue_lifecycle")
    try:
        async with engine.connect() as conn:
            assert await conn.scalar(count) == 0
            await conn.execute(
                text(
                    "SELECT set_config('app.scope', 'department', true),"
                    " set_config('app.department_id', :d, true)"
                ),
                {"d": str(world.b.loc.department.id)},
            )
            assert await conn.scalar(count) == 1
    finally:
        await engine.dispose()


async def test_a_request_leaves_no_scope_behind(world: World) -> None:
    """Pooled connections are reused: an administrator's scope must not outlive its request."""
    for _ in range(3):
        assert (await get(world.admin, "overview"))["totals"]["values"]["issues"] == 6
        assert (await get(world.chairman, "overview"))["totals"]["values"]["issues"] == 5


# Figures -----------------------------------------------------------------------------


async def test_overview_figures(world: World) -> None:
    report = await get(world.chairman, "overview")

    assert report["totals"]["values"] == {
        "issues": 5,
        "open": 2,
        "delayed": 1,
        "resolved": 2,
        "avg_resolution_days": 7.0,
        "median_resolution_days": 7.0,
        "on_time_pct": 50.0,
        "reopened_pct": 50.0,
        "repair_cost": 150,
    }
    assert report["meta"] == {
        "data_as_of": "2026-12-20T12:00:00Z",
        "data_date": "2026-12-20",
        "target_days": 7,
        "includes_sample_data": True,
        "scope": "department",
        "department_id": str(world.a.loc.department.id),
        "department_name": "Department A",
    }


async def test_trend_counts_each_event_in_its_own_month(world: World) -> None:
    trend = rows(await get(world.chairman, "overview"), "trend")

    # Reported 21 Oct, 10 Nov, 20 Nov, 10 Dec, 18 Dec; resolved 14 and 30 Nov.
    assert trend == {
        "2026-10": {"issues": 1, "resolved_in_period": 0},
        "2026-11": {"issues": 2, "resolved_in_period": 2},
        "2026-12": {"issues": 2, "resolved_in_period": 0},
    }


async def test_backlog_is_measured_on_sundays_and_shows_quiet_weeks(world: World) -> None:
    backlog = rows(await get(world.chairman, "overview"), "backlog")

    assert backlog["2026-12-20"] == {"open_at_date": 2, "delayed_at_date": 1}
    assert backlog["2026-12-06"] == {"open_at_date": 0, "delayed_at_date": 0}
    assert all(datetime.fromisoformat(day).isoweekday() == 7 for day in backlog)


async def test_admin_overview_covers_every_department(world: World) -> None:
    report = await get(world.admin, "overview")

    assert report["totals"]["values"]["issues"] == 6
    assert report["totals"]["values"]["repair_cost"] == 1150
    assert report["meta"]["scope"] == "university"
    assert report["meta"]["department_name"] is None


async def test_admin_can_drill_into_one_department(world: World) -> None:
    report = await get(world.admin, "overview", department_id=str(world.b.loc.department.id))

    assert report["totals"]["values"]["issues"] == 1
    assert report["meta"]["department_name"] == "Department B"


async def test_rooms_are_ranked_and_one_room_stays_one_row(world: World) -> None:
    report = await get(world.chairman, "classrooms")

    table = report["tables"]["by_room"]
    assert [(r["label"], r["values"]["issues"]) for r in table["rows"]] == [
        ("Main · 101", 3),
        ("Main · Lab 1", 1),
    ]
    assert rows(report, "by_room_type")["Lab"] == {
        "issues": 1,
        "rooms": 1,
        "issues_per_room": 1.0,
    }


async def test_room_by_problem_heatmap(world: World) -> None:
    matrix = (await get(world.chairman, "classrooms"))["matrices"]["room_by_category"]

    names = [c["label"] for c in matrix["columns"]]
    cells = {r["label"]: dict(zip(names, r["values"], strict=True)) for r in matrix["rows"]}
    assert cells == {
        "Main · 101": {"Plumbing": 2, "Wiring": 1},
        "Main · Lab 1": {"Plumbing": 0, "Wiring": 1},
    }


async def test_problem_tables(world: World) -> None:
    report = await get(world.chairman, "problems")

    assert rows(report, "by_category")["Wiring"]["issues"] == 3
    # Priorities keep their natural order, whatever the counts.
    assert [r["label"] for r in report["tables"]["by_priority"]["rows"]] == [
        "Critical",
        "High",
        "Medium",
    ]
    months = [c["key"] for c in report["matrices"]["category_by_month"]["columns"]]
    assert months == ["2026-10", "2026-11", "2026-12"]


async def test_performance_breaks_time_into_stages(world: World) -> None:
    report = await get(world.chairman, "performance")

    stages = report["totals"]["values"]
    assert stages["days_waiting"] == 1.0
    assert stages["days_repair"] == 2.0
    assert "speed_by_department" not in report["tables"]
    assert "speed_by_department" in (await get(world.admin, "performance"))["tables"]


async def test_costs_by_vendor(world: World) -> None:
    own = await get(world.chairman, "costs")
    everything = await get(world.admin, "costs")

    assert own["totals"]["values"] == {
        "repair_cost": 150,
        "labour_cost": 100,
        "material_cost": 50,
        "repair_jobs": 1,
        "avg_repair_cost": 150,
    }
    assert set(rows(own, "by_vendor")) == {"Fixer"}
    assert set(rows(everything, "by_vendor")) == {"Fixer", "Electric"}


async def test_departments_compare_two_business_processes(world: World) -> None:
    report = await get(world.admin, "departments")

    a = rows(report, "by_department")["Department A"]
    assert (a["issues"], a["repair_cost"], a["rooms"]) == (5, 150, 2)
    assert a["issues_per_room"] == 2.5
    assert len(report["matrices"]["department_by_category"]["rows"]) == 2


# Filters -----------------------------------------------------------------------------


async def test_filters_narrow_every_figure(world: World) -> None:
    async def issues(**params: object) -> int:
        values = (await get(world.chairman, "overview", **params))["totals"]["values"]
        return values["issues"]

    assert await issues(category_id=world.plumbing) == 2
    assert await issues(priority="critical") == 1
    assert await issues(building="Main") == 4
    assert await issues(date_from="2026-12-01") == 2
    assert await issues(date_from="2026-11-01", date_to="2026-11-30") == 2


async def test_priority_filter_reaches_costs_through_the_issue(world: World) -> None:
    medium = await get(world.chairman, "costs", priority="medium")
    critical = await get(world.chairman, "costs", priority="critical")

    assert medium["totals"]["values"]["repair_cost"] == 150
    assert critical["totals"]["values"]["repair_cost"] == 0


async def test_nothing_matching_gives_empty_tables_not_an_error(world: World) -> None:
    for path in ("overview", "classrooms", "problems", "performance", "costs"):
        report = await get(world.chairman, path, building="Nowhere")
        assert all(not t["rows"] for t in report["tables"].values())


async def test_filter_values_are_data_never_sql(world: World) -> None:
    report = await get(world.chairman, "overview", building="' OR 1=1 --")

    assert report["totals"]["values"]["issues"] == 0


@pytest.mark.parametrize(
    "params",
    [
        {"date_from": "2026-12-31", "date_to": "2026-01-01"},
        {"date_from": "yesterday"},
        {"priority": "urgent"},
        {"category_id": "1; DROP TABLE x"},
        {"building": "x" * 201},
    ],
)
async def test_invalid_filters_are_refused(world: World, params: dict) -> None:
    assert (await world.chairman.get(f"{API}/overview", params=params)).status_code == 422


async def test_filter_choices(world: World) -> None:
    own = await get(world.chairman, "filters")
    everything = await get(world.admin, "filters")

    assert own["buildings"] == ["Main"]
    assert everything["buildings"] == ["Annex", "Main"]
    assert [d["label"] for d in own["departments"]] == ["Department A"]
    assert [d["label"] for d in everything["departments"]] == ["Department A", "Department B"]
    assert (own["first_date"], own["last_date"]) == ("2026-10-21", "2026-12-20")


async def test_an_administrator_can_switch_straight_to_another_department(world: World) -> None:
    choices = await get(world.admin, "filters", department_id=str(world.a.loc.department.id))

    assert [d["label"] for d in choices["departments"]] == ["Department A", "Department B"]
    assert choices["buildings"] == ["Main"]


async def test_the_day_of_the_data_is_the_day_on_campus(
    world: World, builder: WarehouseBuilder
) -> None:
    evening = datetime(2026, 12, 20, 20, 0, tzinfo=UTC)  # already the 21st in Lahore
    await builder.conn.execute("UPDATE mart.meta_refresh SET data_as_of = $1", evening)

    assert (await get(world.chairman, "filters"))["last_date"] == "2026-12-21"


# Export ------------------------------------------------------------------------------


async def test_csv_export(world: World) -> None:
    response = await world.chairman.get(f"{API}/export/by_room")

    assert response.headers["content-type"].startswith("text/csv")
    disposition = response.headers["content-disposition"]
    assert "attachment" in disposition and "sample-data" in disposition
    table = list(csv.reader(io.StringIO(response.text.removeprefix("\ufeff"))))
    assert table[0][:2] == ["Room", "Issues"]
    assert table[1][:2] == ["Main · 101", "3"]


async def test_csv_export_of_a_heatmap(world: World) -> None:
    response = await world.chairman.get(f"{API}/export/room_by_category")

    table = list(csv.reader(io.StringIO(response.text.removeprefix("\ufeff"))))
    assert table[0] == ["Room", "Plumbing", "Wiring"]


async def test_csv_cells_cannot_become_formulas(world: World, builder: WarehouseBuilder) -> None:
    dept = world.a.loc.department.id
    room = await builder.room(uuid.uuid4(), dept, '=HYPERLINK("x")', "1")
    await builder.issue(dept, room, await builder.category(uuid.uuid4(), "Z"), reported_days_ago=1)

    text_body = (await world.chairman.get(f"{API}/export/by_room")).text

    assert "'=HYPERLINK" in text_body


async def test_unknown_export_is_not_found(world: World) -> None:
    assert (await world.admin.get(f"{API}/export/users")).status_code == 404


# Pipeline and availability -----------------------------------------------------------


async def test_pipeline_status(world: World, builder: WarehouseBuilder) -> None:
    await builder.pipeline_run("run-0", "succeeded")
    builder.as_of += timedelta(hours=1)
    await builder.pipeline_run("run-1", "failed", "ValueError")

    status = await get(world.admin, "pipeline")

    assert [r["run_id"] for r in status["runs"]] == ["run-1", "run-0"]
    assert status["runs"][0]["error"] == "ValueError"
    assert status["steps"][0]["name"] == "app/issues"
    assert (status["tests_passed"], status["tests_failed"]) == (1, 1)
    assert status["failed_tests"] == ["not_null_room"]


async def test_an_unfinished_warehouse_is_reported_as_unavailable(
    world: World, warehouse_urls: tuple[str, str]
) -> None:
    conn = await asyncpg.connect(warehouse_urls[1])
    try:
        await conn.execute("ALTER SCHEMA mart RENAME TO mart_away")
        response = await world.chairman.get(f"{API}/overview")
    finally:
        await conn.execute("ALTER SCHEMA mart_away RENAME TO mart")
        await conn.close()

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "analytics_unavailable"


@pytest.mark.parametrize(
    "url",
    [
        None,
        "postgresql+asyncpg://nobody:secret-word@127.0.0.1:1/none",
        "postgresql+asyncpg://nobody:secret-word@no-such-host.invalid/none",
    ],
)
async def test_the_rest_of_the_app_works_without_a_warehouse(
    test_database_url: str, tmp_path: Path, url: str | None
) -> None:
    from httpx import ASGITransport

    from tests.factories import DEFAULT_PASSWORD

    async with running_app(test_database_url, tmp_path, warehouse_database_url=url) as application:
        async with application.state.sessionmaker() as session:
            dept = await make_dept(session)
        async with AsyncClient(
            transport=ASGITransport(app=application), base_url="http://test"
        ) as client:
            credentials = {"email": dept.chairman.email, "password": DEFAULT_PASSWORD}
            assert (await client.post("/api/v1/auth/login", json=credentials)).status_code == 200
            analytics = await client.get(f"{API}/overview")
            dashboard = await client.get("/api/v1/dashboard/chairman")

    assert analytics.status_code == 503
    assert analytics.json()["error"]["code"] == "analytics_unavailable"
    assert "secret-word" not in analytics.text
    assert dashboard.status_code == 200


async def test_wrong_warehouse_password_is_unavailable_not_a_crash(
    test_database_url: str, warehouse_urls: tuple[str, str], tmp_path: Path
) -> None:
    from app.db.warehouse import AnalyticsUnavailableError, Scope, Warehouse

    bad = make_url(warehouse_urls[0]).set(password="wrong")
    warehouse = Warehouse(bad.render_as_string(hide_password=False))

    async def probe(conn):
        return await conn.scalar(text("SELECT 1"))

    try:
        with pytest.raises(AnalyticsUnavailableError):
            await warehouse.run(Scope(None), probe)
    finally:
        await warehouse.dispose()
