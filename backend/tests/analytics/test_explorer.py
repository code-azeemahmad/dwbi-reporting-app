"""The explorer: any allowed measure by any allowed dimension, and nothing else."""

import csv
import io
import uuid

import pytest
from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics.semantic_model import DIMENSIONS
from app.services import explorer_service
from tests.analytics.helpers import API, World, get
from tests.conftest import LoginAs
from tests.warehouse import WarehouseBuilder


async def ask(
    client: AsyncClient, measure: str, rows: str, columns: str | None = None, **filters: object
) -> Response:
    body = {"measure": measure, "rows": rows, "columns": columns, "filters": filters}
    return await client.post(f"{API}/query", json=body)


async def answer(client: AsyncClient, *args: str, **filters: object) -> dict:
    response = await ask(client, *args, **filters)
    assert response.status_code == 200, response.text
    return response.json()


def totals(result: dict) -> dict[str, float]:
    return {r["label"]: r["total"] for r in result["rows"]}


def cells(result: dict) -> dict[tuple[str, str], float]:
    heads = [c["label"] for c in result["columns"]]
    return {
        (r["label"], head): value
        for r in result["rows"]
        for head, value in zip(heads, r["values"], strict=True)
    }


# Access ------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["query", "query/csv"])
async def test_only_chairmen_and_administrators_may_ask(
    world: World, anon: AsyncClient, login_as: LoginAs, path: str
) -> None:
    body = {"measure": "issues", "rows": "category"}
    teacher = await login_as(world.a.teacher)

    assert (await anon.post(f"{API}/{path}", json=body)).status_code == 401
    assert (await teacher.post(f"{API}/{path}", json=body)).status_code == 403
    assert (await world.chairman.post(f"{API}/{path}", json=body)).status_code == 200
    assert (await world.admin.post(f"{API}/{path}", json=body)).status_code == 200


async def test_the_model_is_not_for_teachers(
    world: World, anon: AsyncClient, login_as: LoginAs
) -> None:
    teacher = await login_as(world.a.teacher)

    assert (await anon.get(f"{API}/model")).status_code == 401
    assert (await teacher.get(f"{API}/model")).status_code == 403


async def test_chairman_cannot_reach_another_department(world: World) -> None:
    other = str(world.b.loc.department.id)

    assert (await ask(world.chairman, "issues", "category", department_id=other)).status_code == 403
    assert (await ask(world.chairman, "issues", "department")).status_code == 403
    assert (await ask(world.chairman, "issues", "category", "department")).status_code == 403
    assert (await answer(world.chairman, "issues", "room", building="Annex"))["rows"] == []


async def test_chairman_cannot_download_another_department(world: World) -> None:
    body = {
        "measure": "issues",
        "rows": "category",
        "filters": {"department_id": str(world.b.loc.department.id)},
    }

    assert (await world.chairman.post(f"{API}/query/csv", json=body)).status_code == 403


async def test_no_grouping_shows_a_chairman_another_department(world: World) -> None:
    model = await get(world.chairman, "model")
    assert "department" not in {d["name"] for d in model["dimensions"]}
    for measure in ("issues", "repair_cost", "rooms"):
        info = next(m for m in model["measures"] if m["name"] == measure)
        for dimension in info["dimensions"]:
            body = (await ask(world.chairman, measure, dimension)).text
            for foreign in ("Department B", "Annex", "Electric", str(world.b.loc.department.id)):
                assert foreign not in body, f"{foreign} leaked through {measure} by {dimension}"


async def test_a_foreign_room_is_neither_counted_nor_named(
    world: World, builder: WarehouseBuilder
) -> None:
    foreign = await builder.conn.fetchval(
        "SELECT room_id FROM mart.dim_room WHERE building = 'Annex'"
    )

    result = await answer(world.chairman, "issues", "category", room_id=foreign)

    assert (result["rows"], result["total"], result["room_label"]) == ([], 0, None)


async def test_only_the_administrator_sees_the_sql(world: World) -> None:
    shown = (await answer(world.admin, "issues_per_room", "department"))["sql"]
    hidden = (await answer(world.chairman, "issues_per_room", "building"))["sql"]

    assert hidden is None
    assert len(shown) == 2, "one query per business process"
    assert "mart.fct_issue_lifecycle" in shown[0]
    assert "JOIN mart.dim_department" in shown[0]


# Only names from the model -----------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        {"measure": "password_hash", "rows": "category"},
        {"measure": "issues; DROP TABLE x", "rows": "category"},
        {"measure": "issues", "rows": "reporter"},
        {"measure": "issues", "rows": "category", "columns": "1=1"},
        {"measure": "issues", "rows": "category", "columns": "category"},
        {"measure": "issues", "rows": "category", "sql": "SELECT 1"},
        {"measure": "issues", "rows": "category", "filters": {"status": "open"}},
        {"measure": "issues", "rows": "category", "filters": {"date_from": "soon"}},
        {
            "measure": "issues",
            "rows": "category",
            "filters": {"date_from": "2026-12-01", "date_to": "2026-11-01"},
        },
        {"rows": "category"},
    ],
)
async def test_anything_else_is_refused(world: World, body: dict) -> None:
    assert (await world.admin.post(f"{API}/query", json=body)).status_code == 422


@pytest.mark.parametrize(
    ("measure", "rows"),
    [
        ("issues", "vendor"),  # an issue has no vendor
        ("repair_cost", "status"),  # a repair has no status
        ("rooms", "month"),  # rooms are not events
        ("issues", "week"),  # would count only what was reported on Sundays
        ("open_at_date", "category"),  # would add up the same issue day after day
        ("open_at_date", "month"),
    ],
)
async def test_combinations_that_would_mislead_are_refused(
    world: World, measure: str, rows: str
) -> None:
    response = await ask(world.admin, measure, rows)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_everything_the_model_offers_works(world: World) -> None:
    model = await get(world.admin, "model")
    assert {d["name"] for d in model["dimensions"]} == set(DIMENSIONS)
    for measure in model["measures"]:
        for dimension in measure["dimensions"]:
            if measure["needs"] and dimension not in measure["needs"]:
                response = await ask(world.admin, measure["name"], dimension, measure["needs"][0])
            else:
                response = await ask(world.admin, measure["name"], dimension)
            assert response.status_code == 200, (measure["name"], dimension, response.text)


# Figures -----------------------------------------------------------------------------


async def test_one_measure_by_one_dimension(world: World) -> None:
    result = await answer(world.chairman, "issues", "category")

    assert totals(result) == {"Wiring": 3, "Plumbing": 2}
    assert result["total"] == 5
    assert result["columns"] == []


async def test_a_pivot_has_true_totals_on_both_sides(world: World) -> None:
    result = await answer(world.chairman, "issues", "category", "month")

    assert [c["label"] for c in result["columns"]] == ["2026-10", "2026-11", "2026-12"]
    assert [c["total"] for c in result["columns"]] == [1, 2, 2]
    assert totals(result) == {"Wiring": 3, "Plumbing": 2}
    assert cells(result)[("Wiring", "2026-11")] == 0
    assert cells(result)[("Plumbing", "2026-11")] == 2
    assert result["total"] == 5


async def test_totals_of_an_average_are_averages_not_sums(world: World) -> None:
    result = await answer(world.admin, "avg_resolution_days", "category", "department")

    assert cells(result)[("Plumbing", "Department A")] == 7
    assert cells(result)[("Plumbing", "Department B")] == 2
    assert totals(result)["Plumbing"] == 5.3
    assert result["total"] == 5.3


async def test_a_ratio_of_two_processes_can_be_pivoted(world: World) -> None:
    result = await answer(world.admin, "issues_per_room", "department", "room_type")

    assert cells(result)[("Department A", "Lab")] == 1
    assert cells(result)[("Department A", "Classroom")] == 3
    assert cells(result)[("Department B", "Lab")] is None


async def test_drilling_from_year_to_month_to_day(world: World) -> None:
    years = await answer(world.chairman, "issues", "year")
    november = {"date_from": "2026-11-01", "date_to": "2026-11-30"}
    days = await answer(world.chairman, "issues", "day", **november)

    assert totals(years) == {"2026": 5}
    assert {k: v for k, v in totals(days).items() if v} == {"2026-11-10": 1, "2026-11-20": 1}
    assert days["rows"][-1]["label"] == "2026-11-30", "quiet days are shown up to the end"


async def test_drilling_from_department_to_building_to_room(world: World) -> None:
    own = str(world.a.loc.department.id)
    departments = await answer(world.admin, "issues", "department")
    buildings = await answer(world.admin, "issues", "building", department_id=own)
    rooms = await answer(world.admin, "issues", "room", department_id=own, building="Main")
    room = next(r for r in rooms["rows"] if r["label"] == "Main · 101")
    problems = await answer(world.admin, "issues", "category", room_id=room["key"])

    assert totals(departments) == {"Department A": 5, "Department B": 1}
    assert totals(buildings) == {"Main": 4, "No room": 1}
    assert totals(rooms) == {"Main · 101": 3, "Main · Lab 1": 1}
    assert totals(problems) == {"Plumbing": 2, "Wiring": 1}
    assert problems["room_label"] == "Main · 101"


async def test_a_room_keeps_its_history_when_it_changed(world: World) -> None:
    """The lab's issue was reported when it was still a classroom (type 2 history)."""
    rooms = await answer(world.chairman, "issues", "room")
    lab = next(r["key"] for r in rooms["rows"] if r["label"] == "Main · Lab 1")

    assert (await answer(world.chairman, "issues", "category", room_id=lab))["total"] == 1


async def test_the_backlog_is_read_on_a_day_and_never_added_up(world: World) -> None:
    result = await answer(world.chairman, "open_at_date", "category", "week")

    last = result["columns"][-1]
    assert (last["label"], last["total"]) == ("2026-12-20", 2)
    assert cells(result)[("Wiring", "2026-12-20")] == 2
    assert result["total"] is None
    assert set(totals(result).values()) == {None}


async def test_a_backlog_takes_weeks_or_days_not_both(world: World) -> None:
    assert (await ask(world.admin, "open_at_date", "week", "day")).status_code == 422


async def test_a_room_filter_reaches_every_process(world: World) -> None:
    rooms = await answer(world.chairman, "issues", "room")
    room = next(r["key"] for r in rooms["rows"] if r["label"] == "Main · 101")

    backlog = await answer(world.chairman, "open_at_date", "week", room_id=room)

    assert backlog["rows"][-1]["total"] == 1
    assert (await answer(world.chairman, "repair_cost", "vendor", room_id=room))["total"] == 150
    high = {"room_id": room, "priority": "high"}
    assert (await answer(world.chairman, "repair_cost", "vendor", **high))["total"] == 0


async def test_natural_orders_are_kept(world: World) -> None:
    priorities = await answer(world.chairman, "issues", "priority")
    seasons = await answer(world.chairman, "issues", "season")

    assert [r["label"] for r in priorities["rows"]] == ["Critical", "High", "Medium"]
    assert [r["label"] for r in seasons["rows"]] == ["Winter", "Autumn"]


async def test_nothing_matching_is_an_empty_answer(world: World) -> None:
    result = await answer(world.chairman, "issues", "month", "category", building="Nowhere")

    assert (result["rows"], result["columns"], result["total"]) == ([], [], 0)


# Limits and download -----------------------------------------------------------------


async def test_long_answers_are_cut_and_say_so(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(explorer_service, "MAX_ROWS", 2)
    monkeypatch.setattr(explorer_service, "MAX_COLUMNS", 1)

    months = await answer(world.chairman, "issues", "month")
    pivot = await answer(world.chairman, "issues", "month", "category")

    assert [r["label"] for r in months["rows"]] == ["2026-11", "2026-12"], "the latest are kept"
    assert (months["row_count"], months["total"]) == (3, 5)
    assert [c["label"] for c in pivot["columns"]] == ["Wiring"], "the largest is kept"
    assert pivot["column_count"] == 2


async def test_a_question_with_too_many_cells_is_refused(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(explorer_service, "MAX_CELLS", 2)

    response = await ask(world.chairman, "issues", "month", "category")

    assert response.status_code == 422
    assert "filter" in response.json()["error"]["message"]


async def test_csv_has_every_row(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(explorer_service, "MAX_ROWS", 1)
    body = {"measure": "issues", "rows": "category", "columns": "month"}

    response = await world.chairman.post(f"{API}/query/csv", json=body)

    table = list(csv.reader(io.StringIO(response.text.removeprefix("\ufeff"))))
    assert table[0] == ["Problem", "2026-10", "2026-11", "2026-12"]
    assert len(table) == 3
    assert "issues-by-category-and-month-2026-12-20" in response.headers["content-disposition"]


async def test_unknown_filter_members_match_nothing(world: World, db: AsyncSession) -> None:
    hostile = "Main' OR '1'='1"

    assert (await answer(world.admin, "issues", "category", building=hostile))["rows"] == []
    assert (await answer(world.admin, "issues", "category", room_id=str(uuid.uuid4())))[
        "rows"
    ] == []
