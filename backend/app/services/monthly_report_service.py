"""One month in figures, compared with the month before."""

import uuid
from dataclasses import replace
from datetime import date

from sqlalchemy.ext.asyncio import AsyncConnection

from app.analytics.query_builder import Filters
from app.analytics.reports import (
    MONTHLY_FLOW,
    MONTHLY_LEVEL,
    MONTHLY_TABLES,
    MONTHLY_TREND,
)
from app.core.errors import DomainValidationError
from app.core.permissions import Principal
from app.db.warehouse import Warehouse
from app.schemas.analytics import MonthlyFigure, MonthlyReport, Totals
from app.services import analytics_queries as queries
from app.services.analytics_queries import MONTHS_PER_YEAR, month_bounds, shift_month
from app.services.analytics_service import Access, authorise

LEVEL_LABELS = {"open_at_date": "Open at month end", "delayed_at_date": "Delayed at month end"}


def _months(first: date | None, last: date) -> list[str]:
    """Latest first. With no issues at all there is still the current month."""
    month, start = f"{last:%Y-%m}", f"{min(first or last, last):%Y-%m}"
    found = [month]
    while found[-1] > start:
        found.append(shift_month(found[-1], -1))
    return found


def _is_over(month: str, as_of: date) -> bool:
    """The day of the data was still running when the data was taken."""
    return month_bounds(month)[1] < as_of


def _choose(requested: str | None, months: list[str], as_of: date) -> str:
    if requested is not None:
        if requested not in months:
            raise DomainValidationError("There is no data for this month")
        return requested
    running = not _is_over(months[0], as_of)
    return months[1] if running and len(months) > 1 else months[0]


async def _figures(
    conn: AsyncConnection, filters: Filters, month: str, as_of: date
) -> list[Totals]:
    """What happened during the month, and the backlog on its last day (so far)."""
    first, last = month_bounds(month)
    last = min(last, as_of)
    during = replace(filters, date_from=first, date_to=last)
    at_end = replace(filters, date_from=last, date_to=last)
    return [
        await queries.totals(conn, MONTHLY_FLOW, during),
        await queries.totals(conn, MONTHLY_LEVEL, at_end),
    ]


def _compare(current: list[Totals], previous: list[Totals] | None) -> list[MonthlyFigure]:
    before = {k: v for part in previous or [] for k, v in part.values.items()}
    return [
        MonthlyFigure(
            measure=m.model_copy(update={"label": LEVEL_LABELS.get(m.name, m.label)}),
            value=part.values[m.name],
            previous=before.get(m.name),
        )
        for part in current
        for m in part.measures
    ]


async def _build(conn: AsyncConnection, access: Access, requested: str | None) -> MonthlyReport:
    meta = await queries.meta(conn, access.scope)
    as_of, filters = meta.data_date, access.filters
    months = _months(await queries.first_report_date(conn, filters.department_id), as_of)
    month = _choose(requested, months, as_of)
    first, last = month_bounds(month)
    earlier = shift_month(month, -1)
    previous = earlier if earlier in months else None
    year_before = month_bounds(shift_month(month, 1 - MONTHS_PER_YEAR))[0]
    during = replace(filters, date_from=first, date_to=last)
    trend = replace(filters, date_from=year_before, date_to=last)
    return MonthlyReport(
        meta=meta,
        month=month,
        previous_month=previous,
        is_complete=_is_over(month, as_of),
        months=months,
        figures=_compare(
            await _figures(conn, filters, month, as_of),
            await _figures(conn, filters, previous, as_of) if previous else None,
        ),
        tables={
            "trend": await queries.table(conn, MONTHLY_TREND, trend, as_of),
            **{
                name: await queries.table(conn, spec, during, as_of)
                for name, spec in MONTHLY_TABLES.items()
                if access.university or not spec.admin_only
            },
        },
    )


async def monthly_report(
    warehouse: Warehouse, principal: Principal, month: str | None, department_id: uuid.UUID | None
) -> MonthlyReport:
    access = authorise(principal, Filters(department_id=department_id))

    async def work(conn: AsyncConnection) -> MonthlyReport:
        return await _build(conn, access, month)

    return await warehouse.run(access.scope, work)
