"""The explorer: one measure by one or two dimensions, checked against the semantic model."""

import re
from dataclasses import dataclass
from datetime import date

from sqlalchemy import Select, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncConnection

from app.analytics import star_schema as s
from app.analytics.explorer import (
    ADMIN_DIMENSIONS,
    EXPLORER_MEASURES,
    explorer_model,
    measure_info,
)
from app.analytics.query_builder import Filters
from app.analytics.semantic_model import (
    DIMENSIONS,
    SNAPSHOT_PERIODS,
    Dimension,
    is_snapshot,
    splits_by,
)
from app.core.errors import DomainValidationError, PermissionDeniedError
from app.core.permissions import Principal
from app.db.warehouse import Warehouse
from app.schemas.analytics import (
    DimensionInfo,
    ExploreMember,
    ExploreQuery,
    ExploreResult,
    ExplorerModel,
    ExploreRow,
    MatrixRow,
    Member,
    Number,
    ReportMatrix,
    ReportTable,
    TableRow,
)
from app.services import analytics_queries as queries
from app.services.analytics_queries import Cell, Key, Question
from app.services.analytics_service import Access, Export, authorise

# What a screen can show; a download is bound only by the number of cells.
MAX_ROWS = 400
MAX_COLUMNS = 40
MAX_CELLS = 20_000


# Checking the question ---------------------------------------------------------------


@dataclass(frozen=True)
class _Plan:
    measure: str
    dimensions: tuple[Dimension, ...]
    access: Access


def _dimension(name: str, measure: str, principal: Principal) -> Dimension:
    dimension = DIMENSIONS.get(name)
    if dimension is None:
        raise DomainValidationError(f"Unknown dimension: {name}")
    if name in ADMIN_DIMENSIONS and not principal.is_admin:
        raise PermissionDeniedError("Only an administrator can compare departments")
    if not splits_by(measure, name):
        label = measure_info(measure).label
        raise DomainValidationError(f"{label} cannot be split by {dimension.label.lower()}")
    return dimension


def _plan(principal: Principal, question: ExploreQuery) -> _Plan:
    given = question.filters.model_dump()
    if given["priority"] is not None:
        given["priority"] = given["priority"].value
    access = authorise(principal, Filters(**given))
    if question.measure not in EXPLORER_MEASURES:
        raise DomainValidationError(f"Unknown measure: {question.measure}")
    names = [question.rows] + ([question.columns] if question.columns else [])
    if len(set(names)) != len(names):
        raise DomainValidationError("Rows and columns must be different")
    dimensions = tuple(_dimension(n, question.measure, principal) for n in names)
    if is_snapshot(question.measure) and not set(names) & set(SNAPSHOT_PERIODS):
        label = measure_info(question.measure).label
        raise DomainValidationError(f"{label} needs weeks or days as rows or columns")
    if set(SNAPSHOT_PERIODS) <= set(names):
        raise DomainValidationError("Choose either weeks or days, not both")
    return _Plan(question.measure, dimensions, access)


# Putting the answer together ---------------------------------------------------------


@dataclass(frozen=True)
class _Axis:
    members: list[ExploreMember]
    count: int


async def _margin(
    conn: AsyncConnection, plan: _Plan, dimension: Dimension
) -> dict[Key, Number | None]:
    """Totals per member from the data itself: an average of averages would be wrong."""
    if is_snapshot(plan.measure) and dimension.name not in SNAPSHOT_PERIODS:
        return {}
    cells = await queries.drill_across(conn, (dimension,), (plan.measure,), plan.access.filters)
    return {c.keys[0]: c.values[plan.measure] for c in cells}


def _in_order(
    cells: list[Cell], at: int, dimension: Dimension, measure: str, totals: dict
) -> list[tuple[Key, str]]:
    labels = {c.keys[at]: c.labels[at] for c in cells}
    if dimension.order is not None:
        orders = {c.keys[at]: c.orders[at] for c in cells}
        return sorted(labels.items(), key=lambda item: orders[item[0]])
    sizes = dict(totals)
    if not sizes:  # a snapshot has no totals; its cells still show which member is largest
        for c in cells:
            sizes[c.keys[at]] = sizes.get(c.keys[at], 0) + (c.values[measure] or 0)

    def position(item: tuple[Key, str]) -> tuple:
        size = sizes.get(item[0])
        return (size is None, -(size or 0), item[1])

    return sorted(labels.items(), key=position)


def _axis(
    cells: list[Cell], at: int, plan: _Plan, totals: dict, as_of: date, limit: int | None
) -> _Axis:
    """Members along one side. Of a long run of periods the latest are kept."""
    dimension = plan.dimensions[at]
    empty = queries.finish({}, (plan.measure,))[plan.measure] if totals else None
    if dimension.sequence and cells:
        known = [str(c.keys[at]) for c in cells]
        last = max(*known, queries.last_period(dimension, plan.access.filters, as_of))
        ordered = [(p, p) for p in queries.periods(dimension, min(known), last)]
        shown = ordered if limit is None else ordered[-limit:]
    else:
        ordered = _in_order(cells, at, dimension, plan.measure, totals)
        shown = ordered[:limit]
    members = [ExploreMember(key=k, label=n, total=totals.get(k, empty)) for k, n in shown]
    return _Axis(members, len(ordered))


def _readable(statement: Select) -> str:
    """The query with its values filled in, to be read; what runs has them bound."""
    text = str(
        statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
    )
    text = re.sub(r" (LEFT OUTER JOIN|JOIN) ", r"\n  \1 ", text)
    text = text.replace(" GROUP BY ", "\nGROUP BY ")
    return re.sub(r" \n", "\n", text)


def _dimension_info(principal: Principal, name: str) -> DimensionInfo:
    offered = explorer_model(admin=principal.is_admin).dimensions
    return next(d for d in offered if d.name == name)


async def _room_label(conn: AsyncConnection, filters: Filters) -> str | None:
    if filters.room_id is None:
        return None
    r = s.room_now.c
    chosen = [r.room_id == str(filters.room_id), r.is_current]
    if filters.department_id is not None:
        chosen.append(r.department_id == str(filters.department_id))
    return await conn.scalar(select(r.room_label).where(*chosen))


async def _answer(
    conn: AsyncConnection, principal: Principal, plan: _Plan, *, full: bool
) -> ExploreResult:
    filters, measure = plan.access.filters, plan.measure
    meta = await queries.meta(conn, plan.access.scope)
    question = Question(max_rows=MAX_CELLS)
    cells = await queries.drill_across(conn, plan.dimensions, (measure,), filters, question)
    if question.truncated:
        raise DomainValidationError(
            "This question has too many cells. Add a filter or choose a coarser grouping."
        )
    row_limit, column_limit = (None, None) if full else (MAX_ROWS, MAX_COLUMNS)
    pivot = len(plan.dimensions) > 1
    row_totals = (
        await _margin(conn, plan, plan.dimensions[0])
        if pivot
        else {c.keys[0]: c.values[measure] for c in cells}
    )
    rows = _axis(cells, 0, plan, row_totals, meta.data_date, row_limit)
    columns = _Axis([], 0)
    if pivot:
        column_totals = await _margin(conn, plan, plan.dimensions[1])
        columns = _axis(cells, 1, plan, column_totals, meta.data_date, column_limit)
    found = {c.keys: c.values[measure] for c in cells}
    nothing = queries.finish({}, (measure,))[measure]
    total = None
    if not is_snapshot(measure):
        total = (await queries.totals(conn, (measure,), filters)).values[measure]
    infos = [_dimension_info(principal, d.name) for d in plan.dimensions]
    return ExploreResult(
        meta=meta,
        measure=measure_info(measure),
        row_dimension=infos[0],
        column_dimension=infos[1] if pivot else None,
        columns=columns.members,
        rows=[
            ExploreRow(
                **r.model_dump(),
                values=[found.get((r.key, c.key), nothing) for c in columns.members],
            )
            for r in rows.members
        ],
        total=total,
        row_count=rows.count,
        column_count=columns.count,
        room_label=await _room_label(conn, filters),
        sql=[_readable(q) for q in question.statements] if principal.is_admin else None,
    )


# Public operations -------------------------------------------------------------------


def model(principal: Principal) -> ExplorerModel:
    authorise(principal, Filters())
    return explorer_model(admin=principal.is_admin)


async def _explore(
    warehouse: Warehouse, principal: Principal, question: ExploreQuery, *, full: bool
) -> ExploreResult:
    plan = _plan(principal, question)

    async def work(conn: AsyncConnection) -> ExploreResult:
        return await _answer(conn, principal, plan, full=full)

    return await warehouse.run(plan.access.scope, work)


async def explore(
    warehouse: Warehouse, principal: Principal, question: ExploreQuery
) -> ExploreResult:
    return await _explore(warehouse, principal, question, full=False)


async def export(warehouse: Warehouse, principal: Principal, question: ExploreQuery) -> Export:
    result = await _explore(warehouse, principal, question, full=True)
    if result.column_dimension is None:
        name = result.measure.name
        table = ReportTable(
            dimension=result.row_dimension.label,
            measures=[result.measure],
            rows=[TableRow(key=r.key, label=r.label, values={name: r.total}) for r in result.rows],
        )
        return Export(table, result.meta)
    matrix = ReportMatrix(
        row_dimension=result.row_dimension.label,
        column_dimension=result.column_dimension.label,
        measure=result.measure,
        columns=[Member(key=c.key, label=c.label) for c in result.columns],
        rows=[MatrixRow(key=r.key, label=r.label, values=r.values) for r in result.rows],
    )
    return Export(matrix, result.meta)


def export_name(question: ExploreQuery) -> str:
    """Built from names that passed the checks, so it is safe in a header."""
    across = f"_and_{question.columns}" if question.columns else ""
    return f"{question.measure}_by_{question.rows}{across}"
