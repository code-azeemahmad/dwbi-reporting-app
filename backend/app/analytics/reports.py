"""What each table and heatmap on the analytics pages shows, in terms of the semantic model."""

from dataclasses import dataclass

TOP_ROOMS = 15
MONTHLY_ROOMS = 10


@dataclass(frozen=True)
class TableSpec:
    dimension: str
    measures: tuple[str, ...]
    # A measure (largest first), or None for the dimension's natural order.
    order_by: str | None = None
    limit: int | None = None
    # Leave out facts that have no member here ("No room").
    skip_empty_member: bool = False
    admin_only: bool = False


@dataclass(frozen=True)
class MatrixSpec:
    rows: str
    columns: str
    measure: str
    limit: int | None = None
    skip_empty_member: bool = False
    admin_only: bool = False


@dataclass(frozen=True)
class ReportSpec:
    totals: tuple[str, ...]
    tables: tuple[str, ...]
    matrices: tuple[str, ...] = ()


STAGES = ("days_waiting", "days_review", "days_approved", "days_repair", "days_closing")
_SPEED = ("avg_resolution_days", "median_resolution_days", "on_time_pct", "reopened_pct", *STAGES)
_COSTS = ("repair_cost", "labour_cost", "material_cost", "repair_jobs", "avg_repair_cost")
_VOLUME = ("issues", "open", "delayed", "avg_resolution_days")

TABLES = {
    "trend": TableSpec("month", ("issues", "resolved_in_period")),
    "backlog": TableSpec("week", ("open_at_date", "delayed_at_date")),
    "by_status": TableSpec("status", ("issues",)),
    "by_room": TableSpec(
        "room", (*_VOLUME, "repair_cost"), "issues", TOP_ROOMS, skip_empty_member=True
    ),
    "by_building": TableSpec("building", _VOLUME, "issues"),
    "by_room_type": TableSpec(
        "room_type",
        ("issues", "rooms", "issues_per_room"),
        "issues_per_room",
        skip_empty_member=True,
    ),
    "by_category": TableSpec(
        "category", (*_VOLUME, "on_time_pct", "reopened_pct", "repair_cost"), "issues"
    ),
    "by_priority": TableSpec("priority", (*_VOLUME, "on_time_pct")),
    "on_time_trend": TableSpec("month", ("on_time_pct_in_period", "resolution_days_in_period")),
    "speed_by_category": TableSpec("category", _SPEED, "avg_resolution_days"),
    "speed_by_department": TableSpec("department", _SPEED, "avg_resolution_days", admin_only=True),
    "cost_trend": TableSpec("month", ("labour_cost", "material_cost", "repair_cost")),
    "cost_by_category": TableSpec("category", _COSTS, "repair_cost"),
    "cost_by_room": TableSpec("room", _COSTS, "repair_cost", TOP_ROOMS, skip_empty_member=True),
    "by_vendor": TableSpec("vendor", _COSTS, "repair_cost"),
    "cost_by_department": TableSpec("department", _COSTS, "repair_cost", admin_only=True),
    "by_department": TableSpec(
        "department",
        (
            *_VOLUME,
            "on_time_pct",
            "reopened_pct",
            "rooms",
            "issues_per_room",
            "repair_cost",
        ),
        "issues",
        admin_only=True,
    ),
}
MATRICES = {
    "room_by_category": MatrixSpec("room", "category", "issues", TOP_ROOMS, skip_empty_member=True),
    "category_by_month": MatrixSpec("category", "month", "issues"),
    "department_by_category": MatrixSpec("department", "category", "issues", admin_only=True),
}
REPORTS = {
    "overview": ReportSpec(
        (
            "issues",
            "open",
            "delayed",
            "resolved",
            "avg_resolution_days",
            "median_resolution_days",
            "on_time_pct",
            "reopened_pct",
            "repair_cost",
        ),
        ("trend", "backlog", "by_status"),
    ),
    "classrooms": ReportSpec(
        ("issues", "rooms", "issues_per_room"),
        ("by_room", "by_building", "by_room_type"),
        ("room_by_category",),
    ),
    "problems": ReportSpec(("issues",), ("by_category", "by_priority"), ("category_by_month",)),
    "performance": ReportSpec(
        (*_SPEED, "rejected_pct"),
        ("on_time_trend", "speed_by_category", "speed_by_department"),
    ),
    "costs": ReportSpec(
        _COSTS,
        ("cost_trend", "cost_by_category", "cost_by_room", "by_vendor", "cost_by_department"),
    ),
    "departments": ReportSpec((), ("by_department",), ("department_by_category",)),
}

# The monthly report: what happened in the month, and how things stood at its end.
MONTHLY_FLOW = (
    "issues",
    "resolved_in_period",
    "on_time_pct_in_period",
    "resolution_days_in_period",
    "repair_jobs",
    "repair_cost",
)
MONTHLY_LEVEL = ("open_at_date", "delayed_at_date")
MONTHLY_TREND = TableSpec("month", ("issues", "resolved_in_period"))
MONTHLY_TABLES = {
    "by_category": TableSpec("category", ("issues", "resolved_in_period", "repair_cost"), "issues"),
    "by_room": TableSpec(
        "room", ("issues", "resolved_in_period", "repair_cost"), "issues", MONTHLY_ROOMS, True
    ),
    "by_department": TableSpec(
        "department",
        (
            "issues",
            "resolved_in_period",
            "on_time_pct_in_period",
            "resolution_days_in_period",
            "repair_cost",
        ),
        "issues",
        admin_only=True,
    ),
}
