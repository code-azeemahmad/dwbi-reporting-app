"""Reports from the data warehouse: authorisation, queries, and combining their results."""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncConnection

from app.analytics import star_schema as s
from app.analytics.query_builder import Filters, build
from app.analytics.reports import MATRICES, REPORTS, TABLES, MatrixSpec, TableSpec
from app.analytics.semantic_model import (
    DIMENSIONS,
    ISSUES,
    MEASURES,
    DerivedMeasure,
    Dimension,
    Measure,
)
from app.core.errors import DomainValidationError, NotFoundError, PermissionDeniedError
from app.core.permissions import Principal
from app.db.warehouse import AnalyticsUnavailableError, Scope, Warehouse
from app.models.enums import RoleName
from app.schemas.analytics import (
    AnalyticsReport,
    FilterChoices,
    MatrixRow,
    MeasureInfo,
    Member,
    Number,
    PipelineRun,
    PipelineStatus,
    PipelineStep,
    ReportMatrix,
    ReportMeta,
    ReportTable,
    TableRow,
    Totals,
)

DAYS_PER_WEEK = 7
RUNS_SHOWN = 10
# Every date in the warehouse is a day on campus (campus_timezone in dbt_project.yml).
CAMPUS_TIMEZONE = "Asia/Karachi"
DECIMALS = {"count": 0, "currency": 0, "days": 1, "percent": 1, "ratio": 1}
Values = dict[str, Number | None]


# Authorisation -----------------------------------------------------------------------


@dataclass(frozen=True)
class Access:
    """What this caller may see, decided from their roles before any query runs."""

    scope: Scope
    filters: Filters
    # Comparing departments needs the whole university in view.
    university: bool


def authorise(principal: Principal, filters: Filters) -> Access:
    """A chairman sees one department of theirs; an administrator any, or all together."""
    if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
        raise DomainValidationError("The start date must not be after the end date")
    requested = filters.department_id
    if principal.is_admin:
        scope = Scope(str(requested) if requested else None)
        return Access(scope, filters, university=requested is None)
    allowed = principal.departments_with(RoleName.CHAIRMAN)
    if not allowed:
        raise PermissionDeniedError("Analytics is not available for your role")
    if requested is not None and requested not in allowed:
        raise PermissionDeniedError("Not permitted for this department")
    department_id: uuid.UUID = requested or min(allowed, key=str)
    own = replace(filters, department_id=department_id)
    return Access(Scope(str(department_id)), own, university=False)


def _require_admin(principal: Principal) -> None:
    if not principal.is_admin:
        raise PermissionDeniedError("System administrator role required")


# Running queries ---------------------------------------------------------------------


@dataclass
class _Entry:
    key: str | None
    label: str
    order: object
    values: Values


def _round(value: object, unit: str) -> Number | None:
    if value is None:
        return None
    number = round(float(value) if isinstance(value, Decimal) else value, DECIMALS[unit])
    return int(number) if DECIMALS[unit] == 0 else number


def _needed(names: Sequence[str]) -> list[Measure]:
    """The stored measures behind `names`, including both sides of each ratio."""
    found: dict[str, Measure] = {}
    for name in names:
        measure = MEASURES[name]
        parts = (
            (measure.numerator, measure.denominator)
            if isinstance(measure, DerivedMeasure)
            else (name,)
        )
        found |= {part: MEASURES[part] for part in parts}
    return list(found.values())


def _by_process(measures: Iterable[Measure]) -> dict[tuple, list[Measure]]:
    """Each fact is queried on its own; joining facts directly would multiply rows."""
    groups: dict[tuple, list[Measure]] = {}
    for m in measures:
        groups.setdefault((m.fact.name, m.role), []).append(m)
    return groups


def _finish(raw: dict[str, object], names: Sequence[str]) -> Values:
    """Fill gaps, work out ratios and round, once every process has been added."""
    values: Values = {}
    for name in names:
        measure = MEASURES[name]
        if isinstance(measure, DerivedMeasure):
            top, bottom = raw.get(measure.numerator) or 0, raw.get(measure.denominator)
            value = top / bottom if bottom else None
        else:
            value = raw.get(name, 0 if measure.additive else None)
        values[name] = _round(value, measure.unit)
    return values


def _measure_infos(names: Sequence[str]) -> list[MeasureInfo]:
    return [MeasureInfo.model_validate(MEASURES[n]) for n in names]


async def _totals(conn: AsyncConnection, names: Sequence[str], filters: Filters) -> Totals:
    raw: dict[str, object] = {}
    for (_, role), measures in _by_process(_needed(names)).items():
        row = (await conn.execute(build(measures[0].fact, role, (), measures, filters))).one()
        raw |= row._mapping
    return Totals(measures=_measure_infos(names), values=_finish(raw, names))


async def _drill_across(
    conn: AsyncConnection, dimension: Dimension, names: Sequence[str], filters: Filters
) -> list[_Entry]:
    """Query each business process separately and line the answers up on the shared dimension."""
    merged: dict[str | None, _Entry] = {}
    raw: dict[str | None, dict[str, object]] = {}
    for (_, role), measures in _by_process(_needed(names)).items():
        result = await conn.execute(build(measures[0].fact, role, (dimension,), measures, filters))
        for row in result.mappings():
            key = row["key_0"]
            merged.setdefault(key, _Entry(key, row["text_0"], row["order_0"], {}))
            raw.setdefault(key, {}).update({m.name: row[m.name] for m in measures})
    return [replace(e, values=_finish(raw[key], names)) for key, e in merged.items()]


# Tables and heatmaps -----------------------------------------------------------------


def _periods(dimension: Dimension, first: str, last: str) -> list[str]:
    """Every month or Sunday from `first` to `last`, so quiet periods are not skipped."""
    if dimension.name == "month":
        start, end = (int(m[:4]) * 12 + int(m[5:7]) - 1 for m in (first, last))
        return [f"{n // 12:04d}-{n % 12 + 1:02d}" for n in range(start, end + 1)]
    start_day, end_day = date.fromisoformat(first), date.fromisoformat(last)
    weeks = (end_day - start_day).days // DAYS_PER_WEEK
    return [(start_day + timedelta(weeks=n)).isoformat() for n in range(weeks + 1)]


def _last_period(dimension: Dimension, filters: Filters, as_of: date) -> str:
    day = min(filters.date_to or as_of, as_of)
    if dimension.name == "month":
        return f"{day:%Y-%m}"
    return (day - timedelta(days=day.isoweekday() % DAYS_PER_WEEK)).isoformat()


def _fill_periods(
    entries: list[_Entry],
    dimension: Dimension,
    names: Sequence[str],
    filters: Filters,
    as_of: date,
) -> list[_Entry]:
    if not entries:
        return []
    known = {str(e.key): e for e in entries}
    last = max(*known, _last_period(dimension, filters, as_of))
    empty = _finish({}, names)
    return [
        known.get(p, _Entry(p, p, p, dict(empty))) for p in _periods(dimension, min(known), last)
    ]


def _rank(entries: list[_Entry], spec: TableSpec) -> list[_Entry]:
    if spec.order_by is None:
        return sorted(entries, key=lambda e: e.order)
    measure = spec.order_by

    def position(entry: _Entry) -> tuple:
        value = entry.values[measure]
        return (value is None, -(value or 0), entry.label)

    return sorted(entries, key=position)


async def _table(
    conn: AsyncConnection, spec: TableSpec, filters: Filters, as_of: date, *, full: bool = False
) -> ReportTable:
    dimension = DIMENSIONS[spec.dimension]
    entries = await _drill_across(conn, dimension, spec.measures, filters)
    if spec.skip_empty_member:
        entries = [e for e in entries if e.key is not None]
    if dimension.is_time:
        entries = _fill_periods(entries, dimension, spec.measures, filters, as_of)
    ranked = _rank(entries, spec)
    shown = ranked if full else ranked[: spec.limit]
    return ReportTable(
        dimension=dimension.label,
        measures=_measure_infos(spec.measures),
        rows=[TableRow(key=e.key, label=e.label, values=e.values) for e in shown],
    )


def _members(cells: list[dict], axis: int, dimension: Dimension, measure: str) -> list[Member]:
    """One axis: time in order without gaps, anything else by its total, largest first."""
    totals: dict[str | None, float] = {}
    labels: dict[str | None, str] = {}
    for cell in cells:
        key = cell[f"key_{axis}"]
        totals[key] = totals.get(key, 0) + float(cell[measure] or 0)
        labels[key] = cell[f"text_{axis}"]
    if dimension.is_time and totals:
        periods = _periods(dimension, min(map(str, totals)), max(map(str, totals)))
        return [Member(key=p, label=p) for p in periods]
    ordered = sorted(totals, key=lambda k: (-totals[k], labels[k]))
    return [Member(key=k, label=labels[k]) for k in ordered]


async def _matrix(
    conn: AsyncConnection, spec: MatrixSpec, filters: Filters, *, full: bool = False
) -> ReportMatrix:
    down, across = DIMENSIONS[spec.rows], DIMENSIONS[spec.columns]
    measure = _needed((spec.measure,))[0]
    query = build(measure.fact, measure.role, (down, across), (measure,), filters)
    cells = [dict(r) for r in (await conn.execute(query)).mappings()]
    if spec.skip_empty_member:
        cells = [c for c in cells if c["key_0"] is not None]
    rows = _members(cells, 0, down, measure.name)
    rows = rows if full else rows[: spec.limit]
    columns = _members(cells, 1, across, measure.name)
    found = {(c["key_0"], c["key_1"]): _round(c[measure.name], measure.unit) for c in cells}
    nothing = 0 if measure.additive else None
    return ReportMatrix(
        row_dimension=down.label,
        column_dimension=across.label,
        measure=MeasureInfo.model_validate(measure),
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


async def _meta(conn: AsyncConnection, scope: Scope) -> ReportMeta:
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


# Public operations -------------------------------------------------------------------


async def report(
    warehouse: Warehouse, principal: Principal, name: str, filters: Filters
) -> AnalyticsReport:
    access = authorise(principal, filters)
    spec = REPORTS[name]

    async def work(conn: AsyncConnection) -> AnalyticsReport:
        meta = await _meta(conn, access.scope)
        tables = {n: TABLES[n] for n in spec.tables}
        matrices = {n: MATRICES[n] for n in spec.matrices}
        return AnalyticsReport(
            meta=meta,
            totals=await _totals(conn, spec.totals, access.filters),
            tables={
                n: await _table(conn, t, access.filters, meta.data_date)
                for n, t in tables.items()
                if access.university or not t.admin_only
            },
            matrices={
                n: await _matrix(conn, m, access.filters)
                for n, m in matrices.items()
                if access.university or not m.admin_only
            },
        )

    return await warehouse.run(access.scope, work)


async def departments_report(
    warehouse: Warehouse, principal: Principal, filters: Filters
) -> AnalyticsReport:
    """Compares all departments, so a chosen department does not narrow it."""
    _require_admin(principal)
    return await report(warehouse, principal, "departments", replace(filters, department_id=None))


@dataclass(frozen=True)
class Export:
    table: ReportTable | ReportMatrix
    meta: ReportMeta


async def export(warehouse: Warehouse, principal: Principal, name: str, filters: Filters) -> Export:
    """One table or heatmap in full, without the limit used on screen."""
    access = authorise(principal, filters)
    spec = TABLES.get(name) or MATRICES.get(name)
    if spec is None:
        raise NotFoundError("There is no such table to export")
    if spec.admin_only:
        _require_admin(principal)

    async def work(conn: AsyncConnection) -> Export:
        meta = await _meta(conn, access.scope)
        if isinstance(spec, MatrixSpec):
            return Export(await _matrix(conn, spec, access.filters, full=True), meta)
        table = await _table(conn, spec, access.filters, meta.data_date, full=True)
        return Export(table, meta)

    return await warehouse.run(access.scope, work)


async def filter_choices(
    warehouse: Warehouse, principal: Principal, department_id: uuid.UUID | None
) -> FilterChoices:
    access = authorise(principal, Filters(department_id=department_id))
    chosen = access.filters.department_id
    # An administrator can always switch to any department, whichever one is open now.
    scope = Scope(None) if principal.is_admin else access.scope

    async def work(conn: AsyncConnection) -> FilterChoices:
        d, r, c, f = s.dim_department.c, s.room_now.c, s.dim_category.c, ISSUES.source.c
        in_department = [] if chosen is None else [r.department_id == str(chosen)]
        issues_of = [] if chosen is None else [f.department_id == str(chosen)]
        departments = await conn.execute(
            select(d.department_id, d.department_name)
            .where(d.is_current)
            .order_by(d.department_name)
        )
        buildings = await conn.scalars(
            select(r.building)
            .where(r.is_current, r.room_id.is_not(None), *in_department)
            .distinct()
            .order_by(r.building)
        )
        categories = await conn.execute(
            select(c.category_id, c.category_name).order_by(c.category_name)
        )
        first = await conn.scalar(
            select(func.min(s.dim_date.c.full_date))
            .join(ISSUES.source, f.reported_date_key == s.dim_date.c.date_key)
            .where(*issues_of)
        )
        return FilterChoices(
            departments=[Member(key=k, label=n) for k, n in departments],
            buildings=list(buildings),
            categories=[Member(key=k, label=n) for k, n in categories],
            first_date=first,
            last_date=(await _meta(conn, scope)).data_date,
        )

    return await warehouse.run(scope, work)


async def pipeline_status(warehouse: Warehouse, principal: Principal) -> PipelineStatus:
    _require_admin(principal)

    async def work(conn: AsyncConnection) -> PipelineStatus:
        run, step, test = s.pipeline_run.c, s.run_step.c, s.test_result.c
        rows = await conn.execute(
            select(s.pipeline_run).order_by(run.started_at.desc()).limit(RUNS_SHOWN)
        )
        runs = [PipelineRun.model_validate(r) for r in rows]
        if not runs:
            return PipelineStatus(
                runs=[], steps=[], tests_passed=0, tests_failed=0, failed_tests=[]
            )
        latest = runs[0].run_id
        steps = await conn.execute(
            select(s.run_step).where(step.run_id == latest).order_by(step.position)
        )
        tests = await conn.execute(
            select(test.name, test.status).where(test.run_id == latest).order_by(test.name)
        )
        outcomes = [(name, status == "pass") for name, status in tests]
        failed = [name for name, passed in outcomes if not passed]
        return PipelineStatus(
            runs=runs,
            steps=[PipelineStep.model_validate(r) for r in steps],
            tests_passed=len(outcomes) - len(failed),
            tests_failed=len(failed),
            failed_tests=failed,
        )

    return await warehouse.run(Scope(None), work)


def export_filename(name: str, meta: ReportMeta) -> str:
    note = "-includes-sample-data" if meta.includes_sample_data else ""
    return f"{name.replace('_', '-')}-{meta.data_date}{note}.csv"
