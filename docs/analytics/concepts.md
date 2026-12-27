# Concepts and likely questions

## One job for each concept

| Concept | Its job here | Without it |
|---|---|---|
| Data lake | Keeps every raw copy, for each run, exactly as received | A mistake in a later step could not be repaired from the original data |
| Lakehouse | Adds checked types, safe writes and old versions to those files | Files could be half written or change shape without anybody noticing |
| Data vault | Joins the sources and keeps every change | A changed room or a deleted issue would silently rewrite the past |
| Star schema | Makes questions short and fast | Every chart would need the vault's many joins |
| Bus matrix | Makes the facts share their dimensions | Issues and repair costs could not be compared |
| Semantic model | Defines each measure once | Two pages could show two different values for "delayed" |

## Questions an instructor may ask

### Why not just query the application's database?

Three reasons. It mostly holds the present: a room's old type, for example, is gone. It does not contain the room register or the repair costs. And heavy questions would compete with people using the application. Compare [query 4](demo/4-backlog-from-the-app-tables.sql) with [query 5](demo/5-backlog-from-the-star.sql): both ask how many issues were open at each month's end. The first must rebuild every period from 34,585 events. The second reads the answer from a snapshot.

On the development machine the first took roughly 0.3 to 1.3 seconds and the second 0.02 to 0.25. The machine was busy, so take only the direction from this. For a simple question, such as average days by department, both are equally fast at this size. The honest argument is history, combined sources and simple queries first, speed second.

### Is this not too much for 6,000 issues?

For production, yes: a star schema alone would do. The layers are here to show each concept with a real job. The tools were still chosen for the size, which is why there is no Spark and no Airflow.

### Why both a data vault and a star schema?

They are good at opposite things. The vault is easy to load and to extend, and it keeps everything, but a simple question needs many joins. The star is easy to ask, but hard to change once history is inside. Here the star is rebuilt from the vault in every run, so its design can change without losing history.

### Inmon or Kimball?

Both ideas appear. An integrated layer with full history under the reporting tables is Inmon's idea, realised here as a data vault (Linstedt). The reporting layer follows Kimball: facts by business process, conformed dimensions, a bus matrix.

### What is the difference between your lake and your lakehouse?

The lake (bronze) is a folder of files, with no guarantees beyond what the file system gives. The lakehouse (silver) is the same kind of files plus a transaction log. That log gives all-or-nothing writes, a fixed schema and time travel. The files stay open: DuckDB reads them with ordinary SQL, without a database server.

### Why a star and not a snowflake?

Building and floor are columns of `dim_room`, not tables of their own. The repetition costs little in a table of 192 rows and saves two joins in every query.

### Show me a slowly changing dimension.

Room EE-106 was a lecture theatre with 150 seats until 22 May 2026 and has been a lab with 25 seats since. `dim_room` has a row for each version. 34 issues belong to the first and 22 to the second. See [query 1](demo/1-room-history.sql).

### Which rows does your fact table have? (What is the grain?)

One row per issue in the lifecycle fact, one per status change, one per open issue and day, one per repair job. The grain was chosen first; it decides which dimensions and measures fit. See the [bus matrix](bus-matrix.md).

### Why four fact tables?

They have four different grains. Putting repairs into the issue table would repeat the issue for every repair and count it several times. Three of them also show the three classic types: transaction, periodic snapshot and accumulating snapshot.

### Is this ETL or ELT?

Mostly ELT. Raw data is loaded into the lake first, and dbt transforms inside the warehouse. Pseudonyms are the exception: people are replaced by a hash before anything is stored.

### Why no Power BI?

The project does the same job in code: a semantic model, charts, filters, drill-down, cross-filtering, a pivot table, row-level security, shareable links and a printed report. In return, users sign in once, the access rules are the application's own, and everything is tested and under version control. What it lacks is Power BI's free placement of charts on a page. The star schema is ordinary PostgreSQL, so Power BI could be connected later.

### Where are the OLAP operations?

On the Explorer page:

| Operation | Meaning | In the Explorer |
|---|---|---|
| Slice | Fix one dimension | Choose one filter; the label "Slice" appears |
| Dice | Fix two or more | Choose several filters; the label changes to "Dice" |
| Drill down | More detail | "Drill down": year → month → day, or department → building → room |
| Roll up | Less detail | "Roll up" |
| Pivot | Swap rows and columns | "Pivot" |

It is ROLAP: each question becomes a SQL query on the star schema. There is no pre-calculated cube.

### How do you know the numbers are right?

Each run passes 200 data tests before it is published, and one of them compares every issue and its status with the source. The totals of all 15 departments were also compared with the application's own dashboards and agreed.

A good example came up while writing this page. A hand-written query on the application's tables gave 86 open issues for November; the warehouse said 90. The hand-written query was wrong: it had shifted midnight by the time zone in the wrong direction. The corrected query agrees for all 18 months. This is why a measure should be defined once and tested.

### How is privacy protected?

The pipeline reads a fixed list of columns. Names, emails and free text are not on it. Reporters are pseudonyms made with a secret key. A chairman sees one department only, checked in the API and again in the database ([query 6](demo/6-row-level-security.sql)).

### What did you find in the data?

The patterns come from the generator (see [README](README.md#the-data-is-made-up)), so they prove that the analysis works, not anything about the campus. For example:

- 1,342 issues are about wiring, the most common problem; 513 of them were reported in the monsoon months.
- Plumbing peaks in the same months: 392 of 765 issues.
- Automotive Engineering resolves 75 % of its issues within a week, Data Science 16 %.
- Wiring causes the most issues, but financial requests and infrastructure cost the most.

### What would you improve?

A schedule for the runs, a hosted warehouse, alerts when a run fails, and incremental loading of the remaining tables once they grow.
