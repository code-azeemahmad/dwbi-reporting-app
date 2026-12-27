"""Reports from the data warehouse. A chairman sees their department, an administrator all."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response

from app.analytics.query_builder import Filters
from app.db.warehouse import Warehouse
from app.dependencies.auth import AdminPrincipal, CurrentPrincipal
from app.models.enums import IssuePriority
from app.schemas.analytics import (
    AnalyticsReport,
    ExploreQuery,
    ExploreResult,
    ExplorerModel,
    FilterChoices,
    MonthlyReport,
    PipelineStatus,
)
from app.services import analytics_service as svc
from app.services import explorer_service, monthly_report_service
from app.services.csv_export import to_csv

router = APIRouter(prefix="/analytics", tags=["analytics"])


def get_warehouse(request: Request) -> Warehouse:
    return request.app.state.warehouse


def get_filters(
    department_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    building: Annotated[str | None, Query(max_length=200)] = None,
    category_id: uuid.UUID | None = None,
    priority: IssuePriority | None = None,
) -> Filters:
    return Filters(
        department_id=department_id,
        date_from=date_from,
        date_to=date_to,
        building=building,
        category_id=category_id,
        priority=priority.value if priority else None,
    )


WarehouseDep = Annotated[Warehouse, Depends(get_warehouse)]
FiltersDep = Annotated[Filters, Depends(get_filters)]


def _csv_file(result: svc.Export, name: str) -> Response:
    filename = svc.export_filename(name, result.meta)
    return Response(
        to_csv(result.table),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/overview", response_model=AnalyticsReport)
async def overview(principal: CurrentPrincipal, warehouse: WarehouseDep, filters: FiltersDep):
    return await svc.report(warehouse, principal, "overview", filters)


@router.get("/classrooms", response_model=AnalyticsReport)
async def classrooms(principal: CurrentPrincipal, warehouse: WarehouseDep, filters: FiltersDep):
    return await svc.report(warehouse, principal, "classrooms", filters)


@router.get("/problems", response_model=AnalyticsReport)
async def problems(principal: CurrentPrincipal, warehouse: WarehouseDep, filters: FiltersDep):
    return await svc.report(warehouse, principal, "problems", filters)


@router.get("/performance", response_model=AnalyticsReport)
async def performance(principal: CurrentPrincipal, warehouse: WarehouseDep, filters: FiltersDep):
    return await svc.report(warehouse, principal, "performance", filters)


@router.get("/costs", response_model=AnalyticsReport)
async def costs(principal: CurrentPrincipal, warehouse: WarehouseDep, filters: FiltersDep):
    return await svc.report(warehouse, principal, "costs", filters)


@router.get("/departments", response_model=AnalyticsReport)
async def departments(principal: AdminPrincipal, warehouse: WarehouseDep, filters: FiltersDep):
    return await svc.departments_report(warehouse, principal, filters)


@router.get("/filters", response_model=FilterChoices)
async def filter_choices(
    principal: CurrentPrincipal,
    warehouse: WarehouseDep,
    department_id: uuid.UUID | None = None,
):
    return await svc.filter_choices(warehouse, principal, department_id)


@router.get("/pipeline", response_model=PipelineStatus)
async def pipeline(principal: AdminPrincipal, warehouse: WarehouseDep):
    return await svc.pipeline_status(warehouse, principal)


@router.get("/export/{table}", response_class=Response)
async def export(
    table: str, principal: CurrentPrincipal, warehouse: WarehouseDep, filters: FiltersDep
):
    result = await svc.export(warehouse, principal, table, filters)
    return _csv_file(result, table)


@router.get("/monthly", response_model=MonthlyReport)
async def monthly(
    principal: CurrentPrincipal,
    warehouse: WarehouseDep,
    month: Annotated[str | None, Query(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")] = None,
    department_id: uuid.UUID | None = None,
):
    return await monthly_report_service.monthly_report(warehouse, principal, month, department_id)


@router.get("/model", response_model=ExplorerModel)
async def model(principal: CurrentPrincipal):
    return explorer_service.model(principal)


@router.post("/query", response_model=ExploreResult)
async def query(principal: CurrentPrincipal, warehouse: WarehouseDep, question: ExploreQuery):
    return await explorer_service.explore(warehouse, principal, question)


@router.post("/query/csv", response_class=Response)
async def query_csv(principal: CurrentPrincipal, warehouse: WarehouseDep, question: ExploreQuery):
    result = await explorer_service.export(warehouse, principal, question)
    return _csv_file(result, explorer_service.export_name(question))
