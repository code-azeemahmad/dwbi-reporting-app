"""The monthly report: one month, compared with the month before."""

import pytest
from httpx import AsyncClient

from tests.analytics.helpers import API, World, get
from tests.conftest import LoginAs
from tests.warehouse import WarehouseBuilder


def figures(report: dict) -> dict[str, tuple]:
    return {f["measure"]["name"]: (f["value"], f["previous"]) for f in report["figures"]}


async def test_access(world: World, anon: AsyncClient, login_as: LoginAs) -> None:
    other = {"department_id": str(world.b.loc.department.id)}
    teacher = await login_as(world.a.teacher)

    assert (await anon.get(f"{API}/monthly")).status_code == 401
    assert (await teacher.get(f"{API}/monthly")).status_code == 403
    assert (await world.chairman.get(f"{API}/monthly", params=other)).status_code == 403
    assert (await world.admin.get(f"{API}/monthly", params=other)).status_code == 200


async def test_opens_on_the_latest_complete_month(world: World) -> None:
    report = await get(world.chairman, "monthly")

    assert (report["month"], report["previous_month"]) == ("2026-11", "2026-10")
    assert report["is_complete"] is True
    assert report["months"] == ["2026-12", "2026-11", "2026-10"]


async def test_figures_and_the_month_before(world: World) -> None:
    found = figures(await get(world.chairman, "monthly", month="2026-11"))

    assert found["issues"] == (2, 1)
    assert found["resolved_in_period"] == (2, 0)
    assert found["on_time_pct_in_period"] == (50, None)
    assert found["resolution_days_in_period"] == (7, None)
    assert found["repair_cost"] == (150, 0)
    assert found["open_at_date"] == (0, 0)


async def test_a_month_still_running_says_so(world: World) -> None:
    report = await get(world.chairman, "monthly", month="2026-12")

    assert report["is_complete"] is False
    assert figures(report)["open_at_date"] == (2, 0)
    assert figures(report)["delayed_at_date"] == (1, 0)


async def test_the_first_month_has_nothing_to_compare_with(world: World) -> None:
    report = await get(world.chairman, "monthly", month="2026-10")

    assert report["previous_month"] is None
    assert figures(report)["issues"] == (1, None)


async def test_months_start_with_the_department_s_own_data(world: World) -> None:
    other = str(world.b.loc.department.id)

    report = await get(world.admin, "monthly", department_id=other)
    params = {"department_id": other, "month": "2026-10"}
    earlier = await world.admin.get(f"{API}/monthly", params=params)

    assert report["months"] == ["2026-12", "2026-11"]
    assert earlier.status_code == 422


async def test_the_last_day_of_a_month_is_still_running(
    world: World, builder: WarehouseBuilder
) -> None:
    await builder.conn.execute("UPDATE mart.meta_refresh SET data_as_of = '2026-11-30 05:00:00+00'")

    report = await get(world.chairman, "monthly")

    assert (report["month"], report["is_complete"]) == ("2026-10", True)
    running = await get(world.chairman, "monthly", month="2026-11")
    assert running["is_complete"] is False


async def test_tables_cover_the_month_and_the_trend_a_year(world: World) -> None:
    report = await get(world.chairman, "monthly", month="2026-11")
    tables = report["tables"]

    assert [r["label"] for r in tables["trend"]["rows"]] == ["2026-10", "2026-11"]
    assert {r["label"]: r["values"]["issues"] for r in tables["by_category"]["rows"]} == {
        "Plumbing": 2
    }
    assert "by_department" not in tables
    for foreign in ("Department B", "Annex", "Electric"):
        assert foreign not in str(report)


async def test_the_university_version_compares_departments(world: World) -> None:
    report = await get(world.admin, "monthly", month="2026-11")

    rows = report["tables"]["by_department"]["rows"]
    assert {r["label"]: r["values"]["issues"] for r in rows} == {
        "Department A": 2,
        "Department B": 1,
    }
    assert figures(report)["issues"] == (3, 1)


async def test_the_report_agrees_with_the_explorer(world: World) -> None:
    report = await get(world.chairman, "monthly", month="2026-11")
    body = {
        "measure": "issues",
        "rows": "category",
        "filters": {"date_from": "2026-11-01", "date_to": "2026-11-30"},
    }
    explored = (await world.chairman.post(f"{API}/query", json=body)).json()

    assert figures(report)["issues"][0] == explored["total"]


@pytest.mark.parametrize("month", ["2026-13", "2026", "x", "2026-09", "2027-01", "0000-01"])
async def test_months_without_data_are_refused(world: World, month: str) -> None:
    response = await world.chairman.get(f"{API}/monthly", params={"month": month})

    assert response.status_code == 422
