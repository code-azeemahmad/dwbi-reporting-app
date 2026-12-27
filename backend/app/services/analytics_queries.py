"""Runs questions put in terms of the semantic model, and combines the answers."""

import calendar
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Date, Select, cast, func, select
from sqlalchemy.ext.asyncio import AsyncConnection

from app.analytics import star_schema as s
from app.analytics.query_builder import Filters, build
from app.analytics.reports import MatrixSpec, TableSpec
from app.analytics.semantic_model import (
    DIMENSIONS,
    ISSUES,
    MEASURES,
    DerivedMeasure,
    Dimension,
    Measure,
    stored_measures,
)
from app.db.warehouse import AnalyticsUnavailableError, Scope
from app.schemas.analytics import (
    MatrixRow,
    MeasureInfo,
    Member,
    Number,
    ReportMatrix,
    ReportMeta,
    ReportTable,
    TableRow,
    Totals,
)

DAYS_PER_WEEK = 7
MONTHS_PER_YEAR = 12
# Every date in the warehouse is a day on campus (campus_timezone in dbt_project.yml).
CAMPUS_TIMEZONE = "Asia/Karachi"
DECIMALS = {"count": 0, "currency": 0, "days": 1, "percent": 1, "ratio": 1}
Values = dict[str, Number | None]
Key = str | None


@dataclass(frozen=True)
class Cell:
    """The measures of one group; one key, label and sort position per dimension."""

    keys: tuple[Key, ...]
    labels: tuple[str, ...]
    orders: tuple[object, ...]
    values: Values


@dataclass
class Question:
    """How one question may run: a cap on its answer, and a record of its queries."""

    max_rows: int | None = None
    statements: list[Select] = field(default_factory=list)
    truncated: bool = False


# Measures ----------------------------------------------------------------------------


def round_value(value: object, unit: str) -> Number | None:
    if value is None:
        return None
    number = round(float(value) if isinstance(value, Decimal) else value, DECIMALS[unit])
    return int(number) if DECIMALS[unit] == 0 else number


def _needed(names: Sequence[str]) -> list[Measure]:
    """The stored measures behind `names`, including both sides of each ratio."""
    return list({m.name: m for name in names for m in stored_measures(name)}.values())


def _by_process(measures: Iterable[Measure]) -> dict[tuple, list[Measure]]:
    """Each fact is queried on its own; joining facts directly would multiply rows."""
    groups: dict[tuple, list[Measure]] = {}
    for m in measures:
        groups.setdefault((m.fact.name, m.role), []).append(m)
    return groups


def finish(raw: dict[str, object], names: Sequence[str]) -> Values:
    """Fill gaps, work out ratios and round, once every process has been added."""
    values: Values = {}
    for name in names:
        measure = MEASURES[name]
        if isinstance(measure, DerivedMeasure):
            top, bottom = raw.get(measure.numerator) or 0, raw.get(measure.denominator)
            value = top / bottom if bottom else None
        else:
            value = raw.get(name, 0 if measure.additive else None)
        values[name] = round_value(value, measure.unit)
    return values


def measure_infos(names: Sequence[str]) -> list[MeasureInfo]:
    return [MeasureInfo.model_validate(MEASURES[n]) for n in names]


# Queries -----------------------------------------------------------------------------


async def totals(conn: AsyncConnection, names: Sequence[str], filters: Filters) -> Totals:
    raw: dict[str, object] = {}
    for (_, role), measures in _by_process(_needed(names)).items():
        row = (await conn.execute(build(measures[0].fact, role, (), measures, filters))).one()
        raw |= row._mapping
    return Totals(measures=measure_infos(names), values=finish(raw, names))


async def drill_across(
    conn: AsyncConnection,
    dimensions: Sequence[Dimension],
    names: Sequence[str],
    filters: Filters,
    question: Question | None = None,
) -> list[Cell]:
    """Query each business process separately and line the answers up on shared dimensions."""
    question = question or Question()
    axes = range(len(dimensions))
    members: dict[tuple[Key, ...], Cell] = {}
    raw: dict[tuple[Key, ...], dict[str, object]] = {}
    for (_, role), measures in _by_process(_needed(names)).items():
        statement = build(measures[0].fact, role, dimensions, measures, filters)
        question.statements.append(statement)
        if question.max_rows is not None:
            statement = statement.limit(question.max_rows + 1)
        found = (await conn.execute(statement)).mappings().all()
        if question.max_rows is not None and len(found) > question.max_rows:
            question.truncated = True
        for row in found:
            keys, labels, orders = (
                tuple(row[f"{part}_{i}"] for i in axes) for part in ("key", "text", "order")
            )
            members.setdefault(keys, Cell(keys, labels, orders, {}))
            raw.setdefault(keys, {}).update({m.name: row[m.name] for m in measures})
    return [replace(cell, values=finish(raw[keys], names)) for keys, cell in members.items()]


# Periods -----------------------------------------------------------------------------


def _month_number(period: str) -> int:
    return int(period[:4]) * MONTHS_PER_YEAR + int(period[5:7]) - 1


def _month_name(number: int) -> str:
    return f"{number // MONTHS_PER_YEAR:04d}-{number % MONTHS_PER_YEAR + 1:02d}"


def shift_month(month: str, by: int) -> str:
    return _month_name(_month_number(month) + by)


def month_bounds(month: str) -> tuple[date, date]:
    year, number = int(month[:4]), int(month[5:7])
    return date(year, number, 1), date(year, number, calendar.monthrange(year, number)[1])


def periods(dimension: Dimension, first: str, last: str) -> list[str]:
    """Every year, month, Sunday or day from `first` to `last`, so none is skipped."""
    if dimension.name == "year":
        return [f"{year:04d}" for year in range(int(first), int(last) + 1)]
    if dimension.name == "month":
        return [_month_name(n) for n in range(_month_number(first), _month_number(last) + 1)]
    step = DAYS_PER_WEEK if dimension.name == "week" else 1
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    return [(start + timedelta(days=n)).isoformat() for n in range(0, (end - start).days + 1, step)]


def last_period(dimension: Dimension, filters: Filters, as_of: date) -> str:
    day = min(filters.date_to or as_of, as_of)
    match dimension.name:
        case "year":
            return f"{day:%Y}"
        case "month":
            return f"{day:%Y-%m}"
        case "week":
            return (day - timedelta(days=day.isoweekday() % DAYS_PER_WEEK)).isoformat()
        case _:
            return day.isoformat()


# Tables and heatmaps -----------------------------------------------------------------


def _fill_periods(
    cells: list[Cell], dimension: Dimension, names: Sequence[str], filters: Filters, as_of: date
) -> list[Cell]:
    if not cells:
        return []
    known = {str(c.keys[0]): c for c in cells}
    last = max(*known, last_period(dimension, filters, as_of))
    empty = finish({}, names)
    return [
        known.get(p, Cell((p,), (p,), (p,), dict(empty)))
        for p in periods(dimension, min(known), last)
    ]


def _rank(cells: list[Cell], spec: TableSpec) -> list[Cell]:
    if spec.order_by is None:
        return sorted(cells, key=lambda c: c.orders[0])
    measure = spec.order_by

    def position(cell: Cell) -> tuple:
        value = cell.values[measure]
        return (value is None, -(value or 0), cell.labels[0])

    return sorted(cells, key=position)


async def table(
    conn: AsyncConnection, spec: TableSpec, filters: Filters, as_of: date, *, full: bool = False
) -> ReportTable:
    dimension = DIMENSIONS[spec.dimension]
    cells = await drill_across(conn, (dimension,), spec.measures, filters)
    if spec.skip_empty_member:
        cells = [c for c in cells if c.keys[0] is not None]
    if dimension.sequence:
        cells = _fill_periods(cells, dimension, spec.measures, filters, as_of)
    ranked = _rank(cells, spec)
    shown = ranked if full else ranked[: spec.limit]
    return ReportTable(
        dimension=dimension.label,
        measures=measure_infos(spec.measures),
        rows=[TableRow(key=c.keys[0], label=c.labels[0], values=c.values) for c in shown],
    )


def _members(cells: list[Cell], axis: int, dimension: Dimension, measure: str) -> list[Member]:
    """One axis: time in order without gaps, anything else by its total, largest first."""
    sums: dict[Key, float] = {}
    labels: dict[Key, str] = {}
    for cell in cells:
        key = cell.keys[axis]
        sums[key] = sums.get(key, 0) + (cell.values[measure] or 0)
        labels[key] = cell.labels[axis]
    if dimension.sequence and sums:
        shown = periods(dimension, min(map(str, sums)), max(map(str, sums)))
        return [Member(key=p, label=p) for p in shown]
    ordered = sorted(sums, key=lambda k: (-sums[k], labels[k]))
    return [Member(key=k, label=labels[k]) for k in ordered]


async def matrix(
    conn: AsyncConnection, spec: MatrixSpec, filters: Filters, *, full: bool = False
) -> ReportMatrix:
    down, across = DIMENSIONS[spec.rows], DIMENSIONS[spec.columns]
    cells = await drill_across(conn, (down, across), (spec.measure,), filters)
    if spec.skip_empty_member:
        cells = [c for c in cells if c.keys[0] is not None]
    rows = _members(cells, 0, down, spec.measure)
    rows = rows if full else rows[: spec.limit]
    columns = _members(cells, 1, across, spec.measure)
    found = {c.keys: c.values[spec.measure] for c in cells}
    nothing = finish({}, (spec.measure,))[spec.measure]
    return ReportMatrix(
        row_dimension=down.label,
        column_dimension=across.label,
        measure=measure_infos((spec.measure,))[0],
        columns=columns,
        rows=[
            MatrixRow(
                key=r.key,
                label=r.label,
                values=[found.get((r.key, c.key), nothing) for c in columns],
            )
            for r in rows
        ],
    )


# About the data ----------------------------------------------------------------------


async def meta(conn: AsyncConnection, scope: Scope) -> ReportMeta:
    campus_time = func.timezone(CAMPUS_TIMEZONE, s.meta_refresh.c.data_as_of)
    columns = (s.meta_refresh, cast(campus_time, Date).label("data_date"))
    row = (await conn.execute(select(*columns))).mappings().first()
    if row is None:
        raise AnalyticsUnavailableError
    name = None
    if scope.department_id is not None:
        d = s.dim_department.c
        name = await conn.scalar(
            select(d.department_name).where(d.department_id == scope.department_id, d.is_current)
        )
    return ReportMeta(
        **row,
        scope="department" if scope.department_id else "university",
        department_id=scope.department_id,
        department_name=name,
    )


async def first_report_date(conn: AsyncConnection, department_id: object | None) -> date | None:
    f = ISSUES.source.c
    chosen = [] if department_id is None else [f.department_id == str(department_id)]
    return await conn.scalar(
        select(func.min(s.dim_date.c.full_date))
        .join(ISSUES.source, f.reported_date_key == s.dim_date.c.date_key)
        .where(*chosen)
    )
