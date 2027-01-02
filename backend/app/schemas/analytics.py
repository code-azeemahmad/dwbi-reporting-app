import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field

from app.models.enums import IssuePriority
from app.schemas.common import InputSchema, Schema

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


# Explorer ----------------------------------------------------------------------------

ModelName = Annotated[str, Field(min_length=1, max_length=50)]


class ExploreFilters(InputSchema):
    department_id: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    building: Annotated[str | None, Field(max_length=200)] = None
    room_id: uuid.UUID | None = None
    room_type: Annotated[str | None, Field(max_length=50)] = None
    category_id: uuid.UUID | None = None
    priority: IssuePriority | None = None


class ExploreQuery(InputSchema):
    """A question in names from the semantic model. There is no way to send SQL."""

    measure: ModelName
    rows: ModelName
    columns: ModelName | None = None
    filters: ExploreFilters = ExploreFilters()


class DimensionInfo(Schema):
    name: str
    label: str
    # A run of periods, best drawn as a line.
    is_time: bool
    drill_to: str | None


class ExplorerMeasure(MeasureInfo):
    # Dimensions it can be split by, and those of which one is required.
    dimensions: list[str]
    needs: list[str]


class ExplorerModel(Schema):
    measures: list[ExplorerMeasure]
    dimensions: list[DimensionInfo]


class ExploreMember(Member):
    # Worked out from the data, not from the cells; empty where a total has no meaning.
    total: Number | None


class ExploreRow(ExploreMember):
    values: list[Number | None]


class ExploreResult(Schema):
    meta: ReportMeta
    measure: MeasureInfo
    row_dimension: DimensionInfo
    column_dimension: DimensionInfo | None
    columns: list[ExploreMember]
    rows: list[ExploreRow]
    total: Number | None
    # How many there were before the limit for the screen.
    row_count: int
    column_count: int
    # The name of the room the question is limited to.
    room_label: str | None
    # The queries behind the cells, for administrators.
    sql: list[str] | None


# Monthly report ----------------------------------------------------------------------


class MonthlyFigure(Schema):
    measure: MeasureInfo
    value: Number | None
    previous: Number | None


class MonthlyReport(Schema):
    meta: ReportMeta
    month: str
    previous_month: str | None
    # False while the month is still running.
    is_complete: bool
    # Every month that can be reported, latest first.
    months: list[str]
    figures: list[MonthlyFigure]
    tables: dict[str, ReportTable]
