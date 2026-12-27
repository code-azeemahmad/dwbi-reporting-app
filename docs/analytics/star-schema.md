# Star schema

Four fact tables share nine dimensions. The diagram shows the most used star; the others look the same with fewer points.

```mermaid
erDiagram
    dim_date ||--o{ fct_issue_lifecycle : "reported, reviewed, approved, started, resolved, closed"
    dim_department ||--o{ fct_issue_lifecycle : ""
    dim_room ||--o{ fct_issue_lifecycle : ""
    dim_category ||--o{ fct_issue_lifecycle : ""
    dim_priority ||--o{ fct_issue_lifecycle : ""
    dim_status ||--o{ fct_issue_lifecycle : ""
    dim_reporter ||--o{ fct_issue_lifecycle : ""
    dim_issue_flags ||--o{ fct_issue_lifecycle : ""

    fct_issue_lifecycle {
        text issue_number "degenerate dimension"
        int reported_date_key FK
        int resolved_date_key FK
        int department_key FK
        int room_key FK
        int category_key FK
        int issue_count
        int open_count
        int on_time_count
        numeric resolution_days
    }
    dim_room {
        int room_key PK
        text room_id "the application's key"
        text building
        text room_type
        int capacity
        timestamptz valid_from
        timestamptz valid_to
        int version
    }
    dim_date {
        int date_key PK
        date full_date
        text year_month
        text season
        text academic_term
    }
```

The repair star, which brings in the vendor:

```mermaid
erDiagram
    dim_date ||--o{ fct_work_order : "started, completed"
    dim_department ||--o{ fct_work_order : ""
    dim_room ||--o{ fct_work_order : ""
    dim_category ||--o{ fct_work_order : ""
    dim_vendor ||--o{ fct_work_order : ""

    fct_work_order {
        text work_order_no "degenerate dimension"
        text issue_number "degenerate dimension"
        int vendor_key FK
        numeric labour_cost
        numeric material_cost
        numeric total_cost
        int days_taken
    }
```

## Design techniques

| Technique | Where | Why |
|---|---|---|
| Surrogate keys | `room_key`, `department_key`, … | One room can have several versions, so the application's key is not enough |
| Slowly changing dimension, type 2 | `dim_room`, `dim_department` | Old issues keep the room type and capacity of their time |
| Slowly changing dimension, type 1 | `dim_category`, `dim_reporter` | A corrected name should apply everywhere |
| Role-playing dimension | `dim_date`, six times in one fact | One calendar serves "reported", "resolved" and the rest |
| Junk dimension | `dim_issue_flags` | Five yes/no facts in one small table of 32 rows instead of five columns or tables |
| Degenerate dimension | `issue_number`, `work_order_no` | An identifier with nothing else to describe |
| Special row, key -1 | `dim_room` "No room", `dim_date` "Not yet", `dim_status` "New report" | Joins never lose a row because a value is missing |
| Conformed dimension | Date, department, room, category | See the [bus matrix](bus-matrix.md) |

`dim_department` can keep versions, but no department has been renamed so far. `dim_room` has real ones: the second room register, dated 23 May 2026, changed 17 rooms.

Facts also carry `department_id`, the application's own key. Row-level security uses it, and it stays the same when a department gets a new version.

## Can the numbers be added up?

| Kind | Example | Rule |
|---|---|---|
| Additive | Issues, repair cost | Can be summed over anything |
| Semi-additive | Open issues in the daily snapshot | Can be summed over rooms and departments, not over days: an issue open for ten days would count ten times |
| Non-additive | Resolved on time (%), average days | Never summed; calculated again from its parts for every total |

The Explorer follows these rules. It asks for weeks or days when the backlog is chosen, shows no total over time, and gets every total from the data instead of adding up cells.

## Measures

All are defined once, in `backend/app/analytics/semantic_model.py`, and used by every dashboard. The most important ones:

| Measure | Definition |
|---|---|
| Issues | Number of issues reported |
| Open | Status is submitted, under review, approved or in progress |
| Delayed | Open for more than 7 days (the application's own setting, `DELAY_THRESHOLD_DAYS`) |
| Average time to resolve | Mean days from report to the latest resolution |
| Median time to resolve | Half of the issues were resolved faster |
| Resolved on time | Resolved within 7 days ÷ all resolved |
| Reopened | Issues reopened at least once ÷ issues ever resolved |
| Rejected | Rejected ÷ reported |
| Repair cost | Labour plus material, in rupees |
| Issues per room | Issues ÷ rooms in use today; uses two facts |
