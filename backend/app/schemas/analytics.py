from datetime import date, datetime
from typing import Literal

from app.schemas.common import Schema

Number = int | float


class ReportMeta(Schema):
    data_as_of: datetime
    # The same moment as a day on campus, like every date in the warehouse.
    data_date: date
    # An issue open for longer than this is delayed.
    target_days: int
    includes_sample_data: bool
    scope: Literal["department", "university"]
    department_id: str | None
    department_name: str | None


class MeasureInfo(Schema):
    name: str
    label: str
    unit: Literal["count", "days", "percent", "currency", "ratio"]
    description: str


class Totals(Schema):
    measures: list[MeasureInfo]
    values: dict[str, Number | None]


class TableRow(Schema):
    key: str | None
    label: str
    values: dict[str, Number | None]


class ReportTable(Schema):
    dimension: str
    measures: list[MeasureInfo]
    rows: list[TableRow]


class Member(Schema):
    key: str | None
    label: str


class MatrixRow(Member):
    values: list[Number | None]


class ReportMatrix(Schema):
    row_dimension: str
    column_dimension: str
    measure: MeasureInfo
    columns: list[Member]
    rows: list[MatrixRow]


class AnalyticsReport(Schema):
    meta: ReportMeta
    totals: Totals
    tables: dict[str, ReportTable]
    matrices: dict[str, ReportMatrix]


class FilterChoices(Schema):
    departments: list[Member]
    buildings: list[str]
    categories: list[Member]
    first_date: date | None
    last_date: date


class PipelineRun(Schema):
    run_id: str
    started_at: datetime
    finished_at: datetime | None
    status: Literal["running", "succeeded", "failed"]
    error: str | None


class PipelineStep(Schema):
    layer: str
    name: str
    rows: int | None
    quarantined: int
    seconds: float | None


class PipelineStatus(Schema):
    """The latest run in detail, and the ones before it in brief."""

    runs: list[PipelineRun]
    steps: list[PipelineStep]
    tests_passed: int
    tests_failed: int
    failed_tests: list[str]
