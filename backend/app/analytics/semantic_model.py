"""The semantic model: every measure and dimension, defined once.

Dashboards, exports, the explorer and the monthly report name these; none of them writes its own
formula, so "delayed" or "on time" means the same thing on every page.
"""

from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import ColumnElement, FromClause, String, and_, case, cast, func

from app.analytics import star_schema as s

Unit = Literal["count", "days", "percent", "currency", "ratio"]
Join = Literal["date", "department", "room", "category", "priority", "status", "vendor"]
HOURS_PER_DAY = 24
SUNDAY = 7
# The backlog has one value per day; these periods stand for exactly one day.
SNAPSHOT_PERIODS = ("week", "day")


@dataclass(frozen=True)
class Fact:
    """One business process. `dates` maps each role a date can play to its column."""

    name: str
    source: FromClause
    dates: dict[str, str]
    default_date: str | None
    # Dimensions already inside `source`, which need no join.
    contains: frozenset[Join] = frozenset()
    condition: ColumnElement[bool] | None = None

    def has(self, column: str) -> bool:
        return column in self.source.c


ISSUES = Fact(
    "issues",
    s.fct_issue,
    {"reported": "reported_date_key", "resolved": "resolved_date_key"},
    "reported",
)
OPEN_DAILY = Fact("open_daily", s.fct_open_daily, {"snapshot": "date_key"}, "snapshot")
REPAIRS = Fact("repairs", s.fct_work_order, {"started": "started_date_key"}, "started")
ROOMS = Fact(
    "rooms",
    s.room_now,
    {},
    None,
    contains=frozenset({"room"}),
    condition=and_(s.room_now.c.is_current, s.room_now.c.is_active, s.room_now.c.room_id != None),  # noqa: E711
)


@dataclass(frozen=True)
class Measure:
    name: str
    label: str
    unit: Unit
    fact: Fact
    expression: ColumnElement
    description: str
    # Which date of the fact places it in time (the fact's default when empty).
    date_role: str | None = None
    # Additive measures are 0 where nothing happened; averages have no value there.
    additive: bool = False
    # A level read on one day (the backlog): adding days up would count an issue repeatedly.
    snapshot: bool = False

    @property
    def role(self) -> str | None:
        return self.date_role or self.fact.default_date


@dataclass(frozen=True)
class DerivedMeasure:
    """A ratio of two measures, which may come from different business processes."""

    name: str
    label: str
    unit: Unit
    numerator: str
    denominator: str
    description: str
    additive: bool = field(default=False, init=False)


def _total(column: ColumnElement) -> ColumnElement:
    return func.coalesce(func.sum(column), 0)


def _percent(part: ColumnElement, whole: ColumnElement) -> ColumnElement:
    return 100.0 * func.sum(part) / func.nullif(func.sum(whole), 0)


_i, _d, _w = s.fct_issue.c, s.fct_open_daily.c, s.fct_work_order.c
_reopened = case((_i.reopen_count > 0, 1), else_=0)
_ever_resolved = case(((_i.resolved_count > 0) | (_i.reopen_count > 0), 1), else_=0)


def _count(name: str, label: str, column: ColumnElement, description: str, **kw) -> Measure:
    fact = kw.pop("fact", ISSUES)
    return Measure(name, label, "count", fact, _total(column), description, additive=True, **kw)


def _stage(name: str, label: str, column: ColumnElement, description: str) -> Measure:
    return Measure(
        f"days_{name}", label, "days", ISSUES, func.avg(column) / HOURS_PER_DAY, description
    )


def _cost(name: str, label: str, column: ColumnElement, description: str) -> Measure:
    return Measure(name, label, "currency", REPAIRS, _total(column), description, additive=True)


def _on_time(name: str, label: str, description: str, role: str | None = None) -> Measure:
    expression = _percent(_i.on_time_count, _i.resolved_count)
    return Measure(name, label, "percent", ISSUES, expression, description, date_role=role)


_MEASURES: tuple[Measure | DerivedMeasure, ...] = (
    _count("issues", "Issues", _i.issue_count, "Issues reported"),
    _count("open", "Open", _i.open_count, "Not yet resolved, rejected or marked duplicate"),
    _count("delayed", "Delayed", _i.delayed_count, "Open for longer than the target"),
    _count("resolved", "Resolved", _i.resolved_count, "Reported issues that have been resolved"),
    _count(
        "resolved_in_period",
        "Resolved",
        _i.resolved_count,
        "Issues resolved during the period, whenever they were reported",
        date_role="resolved",
    ),
    Measure(
        "avg_resolution_days",
        "Average time to resolve",
        "days",
        ISSUES,
        func.avg(_i.resolution_days),
        "From the report to the resolution",
    ),
    Measure(
        "resolution_days_in_period",
        "Average time to resolve",
        "days",
        ISSUES,
        func.avg(_i.resolution_days),
        "For issues resolved during the period",
        date_role="resolved",
    ),
    Measure(
        "median_resolution_days",
        "Median time to resolve",
        "days",
        ISSUES,
        func.percentile_cont(0.5).within_group(_i.resolution_days),
        "Half of the issues were resolved faster than this",
    ),
    _on_time("on_time_pct", "Resolved on time", "Share of resolved issues that met the target"),
    _on_time(
        "on_time_pct_in_period",
        "Resolved on time",
        "Share of the issues resolved during the period that met the target",
        "resolved",
    ),
    Measure(
        "reopened_pct",
        "Reopened",
        "percent",
        ISSUES,
        _percent(_reopened, _ever_resolved),
        "Share of issues ever resolved that had to be reopened",
    ),
    Measure(
        "rejected_pct",
        "Rejected",
        "percent",
        ISSUES,
        _percent(_i.rejected_count, _i.issue_count),
        "Share of reported issues that were rejected",
    ),
    _stage("waiting", "Waiting for review", _i.hours_waiting, "Submitted, not yet looked at"),
    _stage("review", "Under review", _i.hours_review, "Being reviewed by the chairman"),
    _stage("approved", "Waiting to start", _i.hours_approved, "Approved, work not started"),
    _stage("repair", "Repair", _i.hours_repair, "Work in progress"),
    _stage("closing", "Waiting to close", _i.hours_closing, "Resolved, not yet closed"),
    # Counted on one day: adding up several days would count the same issue again.
    _count(
        "open_at_date",
        "Open",
        _d.open_count,
        "Open at the end of the day",
        fact=OPEN_DAILY,
        snapshot=True,
    ),
    _count(
        "delayed_at_date",
        "Delayed",
        _d.delayed_count,
        "Past the target at the end of the day",
        fact=OPEN_DAILY,
        snapshot=True,
    ),
    _count("repair_jobs", "Repair jobs", _w.work_order_count, "Work orders", fact=REPAIRS),
    _cost("repair_cost", "Repair cost", _w.total_cost, "Labour and material, in rupees"),
    _cost("labour_cost", "Labour", _w.labour_cost, "Labour, in rupees"),
    _cost("material_cost", "Material", _w.material_cost, "Material, in rupees"),
    Measure(
        "avg_repair_cost",
        "Average cost per job",
        "currency",
        REPAIRS,
        func.avg(_w.total_cost),
        "Repair cost divided by the number of jobs",
    ),
    _count(
        "rooms",
        "Rooms",
        case((s.room_now.c.room_id != None, 1), else_=0),  # noqa: E711
        "Rooms in use today",
        fact=ROOMS,
    ),
    DerivedMeasure(
        "issues_per_room",
        "Issues per room",
        "ratio",
        "issues",
        "rooms",
        "Makes departments of different sizes comparable",
    ),
)
MEASURES = {m.name: m for m in _MEASURES}


@dataclass(frozen=True)
class Dimension:
    name: str
    label: str
    join: Join
    key: ColumnElement
    text: ColumnElement
    # Natural order, where a dimension has one (time, priority, status).
    order: ColumnElement | None = None
    condition: ColumnElement[bool] | None = None
    # A run of periods, in which quiet ones are shown as well.
    sequence: bool = False

    @property
    def is_time(self) -> bool:
        return self.join == "date"


_day = func.to_char(s.dim_date.c.full_date, "YYYY-MM-DD")
_year = cast(s.dim_date.c.year, String)
_NO_ROOM = "No room"
# The order of the year on campus, not of the alphabet.
_SEASONS = {"Winter": 1, "Spring": 2, "Summer": 3, "Monsoon": 4, "Autumn": 5}

DIMENSIONS = {
    d.name: d
    for d in (
        Dimension("year", "Year", "date", _year, _year, _year, sequence=True),
        Dimension(
            "month",
            "Month",
            "date",
            s.dim_date.c.year_month,
            s.dim_date.c.year_month,
            s.dim_date.c.year_month,
            sequence=True,
        ),
        Dimension(
            "week",
            "Week ending",
            "date",
            _day,
            _day,
            _day,
            condition=s.dim_date.c.day_of_week == SUNDAY,
            sequence=True,
        ),
        Dimension("day", "Day", "date", _day, _day, _day, sequence=True),
        Dimension(
            "season",
            "Season",
            "date",
            s.dim_date.c.season,
            s.dim_date.c.season,
            case(_SEASONS, value=s.dim_date.c.season),
        ),
        Dimension(
            "department",
            "Department",
            "department",
            s.dim_department.c.department_id,
            s.dim_department.c.department_name,
        ),
        Dimension(
            "building",
            "Building",
            "room",
            s.room_now.c.building,
            func.coalesce(s.room_now.c.building, _NO_ROOM),
        ),
        Dimension(
            "room",
            "Room",
            "room",
            s.room_now.c.room_id,
            func.coalesce(s.room_now.c.room_label, _NO_ROOM),
        ),
        Dimension(
            "room_type",
            "Room type",
            "room",
            s.room_now.c.room_type,
            func.coalesce(s.room_now.c.room_type, _NO_ROOM),
        ),
        Dimension(
            "category",
            "Problem",
            "category",
            s.dim_category.c.category_id,
            s.dim_category.c.category_name,
        ),
        Dimension(
            "priority",
            "Priority",
            "priority",
            s.dim_priority.c.priority,
            s.dim_priority.c.priority_name,
            -s.dim_priority.c.priority_key,
        ),
        Dimension(
            "status",
            "Status",
            "status",
            s.dim_status.c.status,
            s.dim_status.c.status_name,
            s.dim_status.c.status_key,
        ),
        Dimension(
            "vendor",
            "Vendor",
            "vendor",
            s.dim_vendor.c.vendor_name,
            s.dim_vendor.c.vendor_name,
        ),
    )
}


# Which measures can be split by which dimensions --------------------------------------

_KEY_COLUMNS: dict[Join, str] = {
    "department": "department_id",
    "room": "room_key",
    "category": "category_key",
    "priority": "priority_key",
    "status": "status_key",
    "vendor": "vendor_key",
}


def _fact_splits_by(fact: Fact, dimension: Dimension) -> bool:
    if dimension.join in fact.contains:
        return True
    if dimension.is_time:
        return bool(fact.dates)
    return fact.has(_KEY_COLUMNS[dimension.join])


def stored_measures(name: str) -> tuple[Measure, ...]:
    """The measure itself, or both sides of a ratio."""
    measure = MEASURES[name]
    if isinstance(measure, DerivedMeasure):
        return (*stored_measures(measure.numerator), *stored_measures(measure.denominator))
    return (measure,)


def is_snapshot(name: str) -> bool:
    return any(m.snapshot for m in stored_measures(name))


def splits_by(measure: str, dimension: str) -> bool:
    """Whether the split has a meaning; the bus matrix, applied to one question."""
    d = DIMENSIONS[dimension]
    if is_snapshot(measure):
        if d.is_time and d.name not in SNAPSHOT_PERIODS:
            return False
    elif d.condition is not None:
        return False  # "week" stands for its Sunday, which only suits a snapshot
    return all(_fact_splits_by(m.fact, d) for m in stored_measures(measure))
