"""What the explorer offers. Names are chosen here; formulas stay in the semantic model."""

from app.analytics.semantic_model import (
    DIMENSIONS,
    MEASURES,
    SNAPSHOT_PERIODS,
    is_snapshot,
    splits_by,
)
from app.schemas.analytics import DimensionInfo, ExplorerMeasure, ExplorerModel, MeasureInfo

# Measures in the order they are offered. On a dashboard the title says what "Resolved" or
# "Open" refers to; here the name has to say it.
EXPLORER_MEASURES: dict[str, str | None] = {
    "issues": None,
    "resolved_in_period": "Resolved (by the day it was resolved)",
    "open": "Open now",
    "delayed": "Delayed now",
    "open_at_date": "Backlog at the end of the day",
    "delayed_at_date": "Backlog past the target",
    "avg_resolution_days": None,
    "median_resolution_days": None,
    "on_time_pct": None,
    "reopened_pct": None,
    "rejected_pct": None,
    "days_waiting": None,
    "days_review": None,
    "days_approved": None,
    "days_repair": "Repair time",
    "days_closing": None,
    "repair_cost": None,
    "labour_cost": None,
    "material_cost": None,
    "repair_jobs": None,
    "avg_repair_cost": None,
    "rooms": None,
    "issues_per_room": None,
}
# One level of detail further along each hierarchy.
DRILL_DOWN = {"year": "month", "month": "day", "department": "building", "building": "room"}
# Comparing departments needs the whole university in view.
ADMIN_DIMENSIONS = frozenset({"department"})


def measure_info(name: str) -> MeasureInfo:
    info = MeasureInfo.model_validate(MEASURES[name])
    label = EXPLORER_MEASURES[name]
    return info.model_copy(update={"label": label}) if label else info


def _explorer_measure(name: str, dimensions: list[str]) -> ExplorerMeasure:
    return ExplorerMeasure(
        **measure_info(name).model_dump(),
        dimensions=[d for d in dimensions if splits_by(name, d)],
        needs=list(SNAPSHOT_PERIODS) if is_snapshot(name) else [],
    )


def explorer_model(*, admin: bool) -> ExplorerModel:
    names = [n for n in DIMENSIONS if admin or n not in ADMIN_DIMENSIONS]
    return ExplorerModel(
        measures=[_explorer_measure(n, names) for n in EXPLORER_MEASURES],
        dimensions=[
            DimensionInfo(
                name=n,
                label=DIMENSIONS[n].label,
                is_time=DIMENSIONS[n].sequence,
                drill_to=DRILL_DOWN.get(n),
            )
            for n in names
        ],
    )
