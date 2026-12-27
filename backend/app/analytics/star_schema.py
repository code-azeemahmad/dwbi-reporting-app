"""The published star schema (`mart` in the warehouse), as far as the reports read it.

Built and tested by the pipeline in /analytics; nothing here creates or changes it.
"""

from sqlalchemy import TableClause, column, table

MART = "mart"
AUDIT = "audit"


def _table(name: str, columns: str, schema: str = MART) -> TableClause:
    return table(name, *(column(c) for c in columns.split()), schema=schema)


dim_date = _table("dim_date", "date_key full_date year year_month day_of_week season")
dim_department = _table("dim_department", "department_id department_name is_current")
dim_category = _table("dim_category", "category_key category_id category_name")
dim_priority = _table("dim_priority", "priority_key priority priority_name")
dim_status = _table("dim_status", "status_key status status_name")
dim_vendor = _table("dim_vendor", "vendor_key vendor_name")
_dim_room = _table(
    "dim_room",
    "room_key room_id department_id building room_label room_type is_active is_current",
)
# A room has one row per version. Facts point at the version of their day; reports group
# all of a room's facts under its current name, so the dimension is joined twice.
room_then = _dim_room.alias("room_then")
room_now = _dim_room.alias("room_now")

fct_issue = _table(
    "fct_issue_lifecycle",
    "issue_number department_id room_key category_key priority_key status_key"
    " reported_date_key resolved_date_key issue_count open_count delayed_count resolved_count"
    " on_time_count rejected_count reopen_count resolution_days hours_waiting hours_review"
    " hours_approved hours_repair hours_closing",
).alias("issue")
fct_open_daily = _table(
    "fct_open_issue_daily",
    "date_key issue_number department_id room_key category_key priority_key open_count"
    " delayed_count",
).alias("open_daily")
fct_work_order = _table(
    "fct_work_order",
    "work_order_no issue_number department_id room_key category_key vendor_key"
    " started_date_key work_order_count labour_cost material_cost total_cost",
).alias("work_order")
meta_refresh = _table("meta_refresh", "data_as_of target_days includes_sample_data")

pipeline_run = _table("pipeline_run", "run_id started_at finished_at status error", AUDIT)
run_step = _table("run_step", "run_id position layer name rows quarantined seconds", AUDIT)
test_result = _table("test_result", "run_id name status failures", AUDIT)
