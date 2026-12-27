# Data dictionary

Every column of the published star schema (`mart` in the `warehouse` database). For the vault and staging tables, generate the dbt documentation: `docker compose --profile analytics run --rm analytics docs`.

Conventions: `…_key` is a surrogate key and joins to the dimension of that name. Date keys have the form `20261227`; `-1` means "not yet" or "none". All dates are campus dates (Asia/Karachi).

## Dimensions

### dim_date

One row per day, plus one row for "Not yet".

| Column | Type | Meaning |
|---|---|---|
| `date_key` | integer | Primary key, `YYYYMMDD` |
| `full_date` | date | The day |
| `year` | integer | Calendar year |
| `quarter` | integer | 1 to 4 |
| `month` | integer | 1 to 12 |
| `month_name` | text | January, February, … |
| `year_month` | text | `2026-12`; sorts correctly |
| `iso_week` | integer | ISO week number |
| `day_of_week` | integer | 1 = Monday, 7 = Sunday |
| `day_name` | text | Monday, Tuesday, … |
| `is_weekend` | boolean | Saturday or Sunday |
| `season` | text | Winter (Dec–Feb), Spring (Mar–Apr), Summer (May–Jun), Monsoon (Jul–Sep), Autumn (Oct–Nov) |
| `academic_term` | text | Fall semester (Sep–Jan), Spring semester (Feb–Jun), Summer break (Jul–Aug) |

### dim_department

One row per version of a department (type 2).

| Column | Type | Meaning |
|---|---|---|
| `department_key` | integer | Primary key |
| `department_id` | text | The application's id; the same for all versions |
| `department_code` | text | Short code, for example `CSE` |
| `department_name` | text | Name in this version |
| `is_active` | boolean | In use in the application |
| `valid_from` | timestamptz | Start of this version; 1900-01-01 for the first |
| `valid_to` | timestamptz | End of this version; 9999-12-31 for the current one |
| `is_current` | boolean | Is this the current version? |
| `version` | integer | 1, 2, … |

### dim_room

One row per version of a room (type 2), plus "No room" (`-1`) for requests that concern a whole department.

| Column | Type | Meaning |
|---|---|---|
| `room_key` | integer | Primary key |
| `room_id` | text | The application's id; the same for all versions |
| `department_id` | text | The department the room belongs to |
| `building` | text | Building name |
| `floor` | text | Floor name |
| `floor_number` | integer | Floor number for sorting |
| `room_number` | text | For example `EE-106` |
| `room_name` | text | Optional name |
| `room_label` | text | Building and number, for charts |
| `room_type` | text | Classroom, Lab, Lecture Theatre, … From the room register |
| `capacity` | integer | Seats. From the room register |
| `area_sqft` | integer | Area. From the room register |
| `capacity_band` | text | Under 40, 40 to 79, 80 or more seats |
| `is_active` | boolean | Room, floor and building are all in use |
| `valid_from` | timestamptz | Start of this version |
| `valid_to` | timestamptz | End of this version |
| `is_current` | boolean | Is this the current version? |
| `version` | integer | 1, 2, … |

### dim_category

Kinds of problem (type 1).

| Column | Type | Meaning |
|---|---|---|
| `category_key` | integer | Primary key |
| `category_id` | text | The application's id |
| `category_name` | text | Plumbing, Lighting, … |
| `is_financial` | boolean | A request for money instead of a defect |
| `is_active` | boolean | Can be chosen for new reports |

### dim_priority

| Column | Type | Meaning |
|---|---|---|
| `priority_key` | integer | Primary key; 1 = low, 4 = critical |
| `priority` | text | Code used by the application |
| `priority_name` | text | Name for display |

### dim_status

| Column | Type | Meaning |
|---|---|---|
| `status_key` | integer | Primary key, in the order of the workflow; `-1` = new report |
| `status` | text | Code used by the application |
| `status_name` | text | Name for display |
| `status_group` | text | Open, Fixed, Not acted on, None |
| `is_open` | boolean | Counts as open |

### dim_reporter

| Column | Type | Meaning |
|---|---|---|
| `reporter_key` | integer | Primary key |
| `reporter_pseudonym` | text | Keyed hash of the user's id |
| `reporter_role` | text | teacher, chairman, … |
| `is_sample` | boolean | A made-up reporter |

### dim_vendor

| Column | Type | Meaning |
|---|---|---|
| `vendor_key` | integer | Primary key |
| `vendor_name` | text | Who carried out the repair |

### dim_issue_flags

Junk dimension: all 32 combinations of five yes/no facts.

| Column | Type | Meaning |
|---|---|---|
| `flags_key` | integer | Primary key |
| `is_financial` | boolean | The category is financial |
| `was_reopened` | boolean | Reopened at least once |
| `has_photo_or_video` | boolean | Has at least one attachment |
| `is_duplicate` | boolean | Marked as a duplicate |
| `is_sample` | boolean | Made-up issue |

## Facts

### fct_issue_lifecycle

Accumulating snapshot, one row per issue. If an issue was reopened, stage dates come from the latest pass.

| Column | Type | Meaning |
|---|---|---|
| `issue_number` | text | Degenerate dimension, for example `CSE-2026-00438` |
| `issue_id` | text | The application's id |
| `department_id` | text | Used by row-level security |
| `department_key` | integer | Department, in the version valid when reported |
| `room_key` | integer | Room, in the version valid when reported |
| `category_key` | integer | Kind of problem |
| `priority_key` | integer | Current priority |
| `status_key` | integer | Current status |
| `reporter_key` | integer | Pseudonymous reporter |
| `flags_key` | integer | Yes/no facts |
| `reported_date_key` | integer | Reported on |
| `reviewed_date_key` | integer | Review started on |
| `approved_date_key` | integer | Approved on |
| `work_started_date_key` | integer | Work started on |
| `resolved_date_key` | integer | Resolved on |
| `closed_date_key` | integer | Closed on |
| `issue_count` | integer | Always 1 |
| `open_count` | integer | 1 if open |
| `delayed_count` | integer | 1 if open for more than the target of 7 days |
| `resolved_count` | integer | 1 if resolved |
| `on_time_count` | integer | 1 if resolved within the target |
| `rejected_count` | integer | 1 if rejected |
| `reopen_count` | integer | How often it was reopened |
| `resolution_days` | numeric | Days from report to resolution |
| `hours_waiting` | numeric | Hours submitted, waiting for review |
| `hours_review` | numeric | Hours under review |
| `hours_approved` | numeric | Hours approved, waiting for work to start |
| `hours_repair` | numeric | Hours in progress |
| `hours_closing` | numeric | Hours resolved, waiting to be closed |
| `estimated_cost` | numeric | Financial requests only, in rupees |
| `requested_budget` | numeric | Financial requests only, in rupees |
| `reported_at` | timestamptz | Exact time of the report |

### fct_status_transition

Transaction fact, one row per status change.

| Column | Type | Meaning |
|---|---|---|
| `event_id` | text | The application's id of the change |
| `issue_number` | text | Degenerate dimension |
| `department_id` | text | Used by row-level security |
| `department_key` | integer | Department of the issue |
| `room_key` | integer | Room of the issue |
| `category_key` | integer | Kind of problem |
| `priority_key` | integer | Current priority of the issue |
| `date_key` | integer | Day of the change |
| `from_status_key` | integer | Status before; `-1` for a new report |
| `to_status_key` | integer | Status after |
| `transition_count` | integer | Always 1 |
| `reopen_count` | integer | 1 if this change reopened the issue |
| `hours_in_previous_status` | numeric | Time spent in the status before |

### fct_open_issue_daily

Periodic snapshot, one row per issue and day at whose end it was open. Do not add up over days.

| Column | Type | Meaning |
|---|---|---|
| `date_key` | integer | The day |
| `issue_number` | text | Degenerate dimension |
| `department_id` | text | Used by row-level security |
| `department_key` | integer | Department of the issue |
| `room_key` | integer | Room of the issue |
| `category_key` | integer | Kind of problem |
| `priority_key` | integer | Current priority of the issue |
| `status_key` | integer | Status at the end of that day |
| `open_count` | integer | Always 1 |
| `delayed_count` | integer | 1 if older than the target on that day |
| `age_days` | numeric | Age of the issue on that day |

### fct_work_order

Transaction fact, one row per repair job.

| Column | Type | Meaning |
|---|---|---|
| `work_order_no` | text | Degenerate dimension |
| `issue_number` | text | The issue that was repaired |
| `department_id` | text | Used by row-level security |
| `department_key` | integer | Department of the issue |
| `room_key` | integer | Room of the issue |
| `category_key` | integer | Kind of problem |
| `vendor_key` | integer | Who did the work |
| `started_date_key` | integer | Work started on |
| `completed_date_key` | integer | Work completed on |
| `work_order_count` | integer | Always 1 |
| `labour_cost` | numeric | In rupees |
| `material_cost` | numeric | In rupees |
| `total_cost` | numeric | Labour plus material |
| `days_taken` | integer | Days from start to completion |

## Information about the load

### meta_refresh

One row about the published data.

| Column | Type | Meaning |
|---|---|---|
| `run_id` | text | The run that produced it |
| `data_as_of` | timestamptz | The moment the data describes; shown on every analytics page |
| `target_days` | integer | The target used for "delayed" and "on time" |
| `includes_sample_data` | boolean | Shows the "Includes sample data" label |

The schema `audit` records each run (`pipeline_run`), its steps with row counts (`run_step`) and its test results (`test_result`). The administrator sees them under **Analytics → Data pipeline**.
