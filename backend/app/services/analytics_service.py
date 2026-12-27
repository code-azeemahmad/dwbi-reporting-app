"""Reports from the data warehouse: who may see what, and what each page contains."""

import uuid
from dataclasses import dataclass, replace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection

from app.analytics import star_schema as s
from app.analytics.query_builder import Filters
from app.analytics.reports import MATRICES, REPORTS, TABLES, MatrixSpec
from app.core.errors import DomainValidationError, NotFoundError, PermissionDeniedError
from app.core.permissions import Principal
from app.db.warehouse import Scope, Warehouse
from app.models.enums import RoleName
from app.schemas.analytics import (
    AnalyticsReport,
    FilterChoices,
    Member,
    PipelineRun,
    PipelineStatus,
    PipelineStep,
    ReportMatrix,
    ReportMeta,
    ReportTable,
)
from app.services import analytics_queries as queries

RUNS_SHOWN = 10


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


def require_admin(principal: Principal) -> None:
    if not principal.is_admin:
        raise PermissionDeniedError("System administrator role required")


# Public operations -------------------------------------------------------------------


async def report(
    warehouse: Warehouse, principal: Principal, name: str, filters: Filters
) -> AnalyticsReport:
    access = authorise(principal, filters)
    spec = REPORTS[name]

    async def work(conn: AsyncConnection) -> AnalyticsReport:
        meta = await queries.meta(conn, access.scope)
        tables = {n: TABLES[n] for n in spec.tables}
        matrices = {n: MATRICES[n] for n in spec.matrices}
        return AnalyticsReport(
            meta=meta,
            totals=await queries.totals(conn, spec.totals, access.filters),
            tables={
                n: await queries.table(conn, t, access.filters, meta.data_date)
                for n, t in tables.items()
                if access.university or not t.admin_only
            },
            matrices={
                n: await queries.matrix(conn, m, access.filters)
                for n, m in matrices.items()
                if access.university or not m.admin_only
            },
        )

    return await warehouse.run(access.scope, work)


async def departments_report(
    warehouse: Warehouse, principal: Principal, filters: Filters
) -> AnalyticsReport:
    """Compares all departments, so a chosen department does not narrow it."""
    require_admin(principal)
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
        require_admin(principal)

    async def work(conn: AsyncConnection) -> Export:
        meta = await queries.meta(conn, access.scope)
        if isinstance(spec, MatrixSpec):
            return Export(await queries.matrix(conn, spec, access.filters, full=True), meta)
        table = await queries.table(conn, spec, access.filters, meta.data_date, full=True)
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
        d, r, c = s.dim_department.c, s.room_now.c, s.dim_category.c
        in_department = [] if chosen is None else [r.department_id == str(chosen)]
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
        first = await queries.first_report_date(conn, chosen)
        return FilterChoices(
            departments=[Member(key=k, label=n) for k, n in departments],
            buildings=list(buildings),
            categories=[Member(key=k, label=n) for k, n in categories],
            first_date=first,
            last_date=(await queries.meta(conn, scope)).data_date,
        )

    return await warehouse.run(scope, work)


async def pipeline_status(warehouse: Warehouse, principal: Principal) -> PipelineStatus:
    require_admin(principal)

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
