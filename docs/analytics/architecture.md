# Architecture

One command runs everything: `docker compose --profile analytics run --rm analytics run`. It takes about one to two minutes on the development machine.

## What happens in a run

| Step | Input | What is done | Output |
|---|---|---|---|
| 1. Bronze | Application database, CSV files | Copied unchanged into a new folder for this run. Only allowed columns are read; people become pseudonyms | `lake/bronze/<source>/<table>/run_id=…` |
| 2. Silver | Bronze files of this run | Text trimmed, types fixed, rules checked, duplicates removed | Delta tables in `lake/silver/<table>` |
| 3. Raw | Silver tables | Copied into PostgreSQL as they are | Schema `raw` |
| 4. Data vault | `raw` | New keys and changed values are added; nothing is overwritten | Schema `vault` |
| 5. Star schema | `vault` | Facts and dimensions are built from scratch | Schema `mart_build` |
| 6. Tests | Vault and star | 200 checks, for example "every issue is in the star with the same status" | Schema `audit` |
| 7. Publish | `mart_build` | Swapped with the live schema in one transaction | Schema `mart` |

DuckDB does the work on files (step 2), dbt the work in the database (steps 4 to 6), and Python connects them.

## When something goes wrong

| Problem | What happens |
|---|---|
| A bad row in a CSV file | The row goes to `lake/quarantine` with the reason and is counted. The run continues |
| A bad row from the application | The run stops. The application checks its own data, so this means something is wrong |
| A data test fails | The new star schema is not published. Dashboards keep the last good data |
| The run is started twice at once | The second one stops: a lock allows one run at a time |
| The same run is repeated | No duplicates. Silver tables get a new version only if their content changed |
| The warehouse is not reachable | Only the Analytics page says so. The rest of the application is unaffected |

## Full and incremental loading

Most tables are small and are copied completely in every run. The status history is the largest table and is only ever added to, so only new entries are fetched, with one day of overlap. The total is then compared with the source; if it does not match, the whole history is fetched again.

## Access

There are two independent checks on every analytics request:

1. The API refuses a chairman any department but their own, and refuses teachers altogether.
2. The API's database login can only read. Row-level security in the warehouse shows it no rows until the API states whose data the request is about.

The second check guards against a forgotten filter in the code. It does not protect against a stolen database password, because that login could state any scope.

The warehouse stores no names, email addresses, issue titles, descriptions or comments. Reporters appear as a keyed hash, enough to count them but not to name them.

## Tools

| Tool | Used for | Why this one |
|---|---|---|
| Parquet, Delta Lake (`deltalake`) | Lake and lakehouse files | Open formats; Delta adds transactions and versions without a server |
| DuckDB | SQL on files | Runs inside the pipeline; no cluster needed |
| PostgreSQL | Vault and star schema | Already used by the application |
| dbt | Building and testing the tables | Works out the order of the models, tests them and draws the lineage |
| FastAPI, Next.js, Recharts | Dashboards and explorer | Already in the application, so sign-in and access rules are shared |

Spark and Airflow were left out. They solve problems of size and scheduling that 6,000 issues and one command do not have.

## Limits

- Data is as fresh as the last run. The live site's warehouse is refreshed every night.
- There are two warehouses, one on the development machine and one on Neon for the live site (ADR-022). The live one is refreshed every night (ADR-023), the local one by hand.
- Without partitioning or columnar storage in PostgreSQL, the design suits this volume, not billions of rows.

## Lineage

`docker compose --profile analytics run --rm analytics docs` writes `analytics/dbt/target/static_index.html`. Open it in a browser and use the button at the bottom right for the lineage graph.
