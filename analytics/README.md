# Data pipeline

Turns the application's data into a data warehouse. The reasons are in ADR-017
(`docs/architecture/decisions.md`); the design is explained in
[docs/analytics](../docs/analytics/README.md).

```
app database (read-only) ─┐
room register (CSV) ──────┼─► bronze ─► silver ─► raw ─► vault ─► mart_build ─► tests ─► mart
work orders (CSV) ────────┘   files     Delta     └────────── PostgreSQL "warehouse" ──────────┘
```

## Set-up (once)

1. Fill in `WAREHOUSE_ETL_PASSWORD`, `WAREHOUSE_READER_PASSWORD` and `ANALYTICS_HASH_KEY` in `.env`.
2. With sample data loaded, write its CSV files:
   `docker compose exec backend python -m app.cli export-sample-sources`
3. `docker compose --profile analytics build analytics` (downloads about 200 MB).

## Commands

Start each with `docker compose --profile analytics run --rm analytics`:

| Command | What it does |
|---|---|
| `run` | Refreshes everything. Safe to repeat |
| `status` | The last runs, with test counts and errors |
| `history issues` | Versions of a lakehouse table |
| `query "SELECT count(*) FROM issues" --version 0` | SQL on the lakehouse, now or at an older version |
| `docs` | Writes `dbt/target/static_index.html`: every table and the lineage graph |

`analytics-hosted` in place of `analytics` does the same for the warehouse behind the live site (ADR-022). Both use the same lake, so do not run them at the same time.

## How the application reads it

The Analytics page signs in as `warehouse_reader`. `compose.yaml` builds `WAREHOUSE_DATABASE_URL` from `WAREHOUSE_READER_PASSWORD`; without it, only that page is unavailable. After changing `dbt/models/mart`, update `backend/app/analytics/star_schema.py` and the test copy, `backend/tests/warehouse_schema.sql`.

## Where things are

| Path | Content |
|---|---|
| `pipeline/app_source.py` | What may be read from the application, column by column |
| `pipeline/silver.py` | Lakehouse tables and their quality rules |
| `pipeline/warehouse.py` | Logins, loading, row-level security, publishing |
| `dbt/models/vault` | Hubs, links, satellites, and the business vault built on them |
| `dbt/models/mart` | Dimensions and facts |
| `lake/` | The files (not in Git) |

## Tests

They create and drop `pipeline_test_*` databases on the local server:

```bash
docker compose --profile analytics run --rm --entrypoint pytest analytics -q
```
