# Data vault

The vault sits between the lakehouse and the star schema. It has two jobs: join three sources that know nothing of each other, and never forget a change.

```mermaid
flowchart LR
    HI(["hub_issue<br/>issue number"])
    HD(["hub_department<br/>department id"])
    HR(["hub_room<br/>room id"])
    HC(["hub_category<br/>category id"])
    HP(["hub_person<br/>pseudonym"])
    HW(["hub_work_order<br/>order number"])
    HV(["hub_vendor<br/>vendor name"])

    LC{{"link_issue_context"}}
    LR{{"link_room_department"}}
    LW{{"link_work_order_issue"}}
    LS{{"link_status_change<br/>(events)"}}

    HI --- LC
    HD --- LC
    HR --- LC
    HC --- LC
    HP --- LC
    HR --- LR
    HD --- LR
    HW --- LW
    HI --- LW
    HV --- LW
    HI --- LS
    HP --- LS

    SI["sat_issue_app"] -.- HI
    SD["sat_department_app"] -.- HD
    SR1["sat_room_app<br/>name, building"] -.- HR
    SR2["sat_room_register<br/>type, capacity"] -.- HR
    SC["sat_category_app"] -.- HC
    SP["sat_person_app"] -.- HP
    SW["sat_work_order"] -.- HW
    LC -.- E1["eff_sat_issue_context"]
    LR -.- E2["eff_sat_room_department"]
    LW -.- E3["eff_sat_work_order_issue"]
```

Rounded boxes are hubs, hexagons are links, square boxes are satellites.

## The three building blocks

| Block | Holds | Example |
|---|---|---|
| Hub | One row per business key, for ever | Issue `CSE-2026-00438` exists |
| Link | One row per relation between hubs | That issue belongs to this room and this department |
| Satellite | The descriptive values, one row per version | Its status was "closed" in one run and "under review" in the next |

Every row records when it was loaded (`load_date`) and from where (`record_source`). Keys are MD5 hashes of the business key, so each table can be loaded without looking anything up in another. A satellite also stores a hash of its values (`hash_diff`); a new row is added only when that hash changes.

## Where it earns its place

**Two sources, one room.** The application knows a room's name and building. The register knows its type and capacity. Each has its own satellite on the same hub, so either can change without touching the other.

**Two sources, one issue.** Work orders mention issue numbers. `hub_issue` is fed by both the application and the work orders, so a repair for an unknown issue is noticed and reported by a test instead of being lost.

**Deletions.** If an issue disappears from the application, its satellite gets a new version with `is_deleted = true`. The star schema leaves it out; the vault still knows it existed.

**Changing relations.** If a work order is corrected to another issue, the effectivity satellite (`eff_sat_…`) records which link is valid now and which was valid before.

## Business vault

These tables apply rules on top of the raw vault and are rebuilt in every run:

| Table | Purpose |
|---|---|
| `bv_issue_current` | The current version of every issue that still exists |
| `bv_status_interval` | Turns status changes into periods: from when until when an issue had each status |
| `pit_room` | Point-in-time table: for each period, which version of the two room satellites was valid. `dim_room` is built from it |

## What to know about the history

- The vault sees the state at each run. Two changes between runs appear as one, except status changes, which the application records one by one.
- The room register carries its own effective dates, so its history is exact even though both files were loaded on the same day.
- The vault tables are insert-only and protected against dbt's "full refresh", which would erase the history.

To see an issue's versions, run [demo/2-issue-in-the-vault.sql](demo/2-issue-in-the-vault.sql) after a status has changed between two pipeline runs.
