# Source to target

How each table is filled, and which rules its rows must pass. The code is in `analytics/pipeline/app_source.py` (what is read), `analytics/pipeline/silver.py` (rules) and `analytics/dbt/models/` (vault and star).

## 1. Sources to bronze

| Source | Read | Left out on purpose |
|---|---|---|
| Application, 8 queries | Departments, buildings, floors, rooms, categories, people (role only), issues, status history | Names, emails, passwords, titles, descriptions, justifications, comments, reasons, photos |
| `room_register_*.csv` | All columns | |
| `work_orders*.csv` | All columns | |

The user's id becomes a keyed hash (HMAC-SHA-256, first 32 characters) before anything is written to disk.

## 2. Bronze to silver

| Silver table | Key | From | Changes | Rules |
|---|---|---|---|---|
| `departments` | `department_id` | `departments` | Text trimmed | Has a code |
| `rooms` | `room_id` | `rooms`, `floors`, `buildings` | Three tables become one; a room counts as active only if its floor and building are | Belongs to a department |
| `categories` | `category_id` | `issue_categories` | Text trimmed | Has a name |
| `people` | `person` | `people` | None | Key is present |
| `issues` | `issue_number` | `issues` | None | Known priority; known status; not resolved before it was created |
| `status_changes` | `event_id` | `issue_status_history` | New events added to the known ones | Known status |
| `room_register` | Department code, building, room number, effective date | CSV | Text becomes numbers and dates | Names a room; has a date and a type; capacity from 1 to 2,000 |
| `work_orders` | `work_order_no` | CSV | Text becomes dates and amounts; currency in capitals | Has a vendor and a start date; does not end before it starts; costs are not negative; in PKR |

Every table also needs a unique, non-empty key. A broken rule stops the run for the application's tables. For the CSV files the row is set aside in `lake/quarantine` with the reason.

## 3. Silver to data vault

| Vault table | From | Business key or content |
|---|---|---|
| `hub_department`, `hub_room`, `hub_category` | Application (rooms also from the register) | The application's permanent id, because names can be edited |
| `hub_issue` | Application and work orders | Issue number, known to both |
| `hub_person` | Application | Pseudonym |
| `hub_work_order`, `hub_vendor` | Work orders | Order number, vendor name |
| `link_issue_context` | Issues | Issue, department, room, category, reporter |
| `link_room_department` | Rooms | Room, department |
| `link_work_order_issue` | Work orders | Order, issue, vendor |
| `link_status_change` | Status changes | Issue, person, old and new status, time |
| `sat_…` | The source in its name | Descriptive columns and their `hash_diff` |
| `eff_sat_…` | Same as its link | Which relation is valid since when |

The register names rooms by department code, building and room number. `stg_room_register` looks up the application's room id from these. Rows that match no room produce a warning.

## 4. Data vault to star schema

| Target | From | Main rules |
|---|---|---|
| `dim_date` | Generated | Every day from the start of the first year with issues to the end of next year; seasons and semesters by month |
| `dim_department` | `sat_department_app` | One row per version |
| `dim_room` | `pit_room`, `sat_room_app`, `sat_room_register` | One row per version of either source; capacity bands; plus "No room" |
| `dim_category`, `dim_reporter` | Latest satellite version | One row each |
| `dim_vendor` | `hub_vendor` | One row each |
| `dim_priority`, `dim_status`, `dim_issue_flags` | Fixed lists | |
| `fct_issue_lifecycle` | `bv_issue_current`, `bv_status_interval` | Dates in campus time (Asia/Karachi). After a reopening, stage dates come from the latest pass and stage hours add up |
| `fct_status_transition` | `bv_status_interval` | Time in the previous status from the event before |
| `fct_open_issue_daily` | `bv_status_interval` | One row for each day at whose end the issue was open; today counts up to the moment of the run |
| `fct_work_order` | `sat_work_order` and its link | Latest version; only orders still in a file; total = labour + material |

The room and department keys of an issue point at the version valid when it was reported. Repairs, status changes and daily rows take their keys from the issue.

## 5. Tests before publishing

Besides unique keys, missing values and valid references for the tables of the vault and the star:

| Test | Makes sure that |
|---|---|
| `every_issue_is_in_the_star` | The star has exactly the application's issues, each with the same status |
| `history_ends_in_the_current_status` | The last status change matches the issue's status |
| `backlog_matches_open_issues` | Today's snapshot and the open issues agree, in total and for delayed ones |
| `one_snapshot_row_per_issue_and_day` | Nobody is counted twice in a day |
| `versions_do_not_overlap` | A room or department has one version at any time |
| `register_rooms_are_known` (warning) | Register rows match a room |
| `work_orders_have_an_issue` (warning) | Repairs match an issue |
