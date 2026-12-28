"""The PostgreSQL warehouse: set-up, loading the silver tables, publishing the star schema."""

import csv
import io
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg2
import pyarrow as pa
from psycopg2 import sql

from pipeline.config import ETL_ROLE, READER_ROLE, Config
from pipeline.silver import SILVER, read_delta, silver_path

RUN_LOCK = 7_172_026  # advisory lock: one pipeline run at a time
READER_TIMEOUT = "15s"
SWAP_TIMEOUT = "20s"  # longer than a reader can hold a table
BUILD, LIVE, OLD = "mart_build", "mart", "mart_old"
SCOPED_COLUMN = "department_id"

AUDIT_DDL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE TABLE IF NOT EXISTS audit.pipeline_run (
    run_id text PRIMARY KEY,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    status text NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    error text
);
CREATE TABLE IF NOT EXISTS audit.run_step (
    run_id text NOT NULL REFERENCES audit.pipeline_run ON DELETE CASCADE,
    position int NOT NULL,
    layer text NOT NULL,
    name text NOT NULL,
    rows bigint,
    quarantined bigint NOT NULL DEFAULT 0,
    seconds numeric(10, 2),
    PRIMARY KEY (run_id, position)
);
CREATE TABLE IF NOT EXISTS audit.test_result (
    run_id text NOT NULL REFERENCES audit.pipeline_run ON DELETE CASCADE,
    name text NOT NULL,
    status text NOT NULL,
    failures bigint,
    PRIMARY KEY (run_id, name)
);
"""


@contextmanager
def connect(dsn: str, *, autocommit: bool = False) -> Iterator[psycopg2.extensions.connection]:
    """Commits on success, rolls back on error, always closes."""
    conn = psycopg2.connect(dsn, connect_timeout=15)
    conn.autocommit = autocommit
    try:
        yield conn
        if not autocommit:
            conn.commit()
    except BaseException:
        if not autocommit:
            conn.rollback()
        raise
    finally:
        conn.close()


def _exists(cur, query: str, value: str) -> bool:
    cur.execute(query, (value,))
    return cur.fetchone() is not None


def initialise(config: Config) -> None:
    """Create the database, the two logins and the audit tables. Safe to repeat."""
    database = sql.Identifier(config.warehouse_db)
    etl, reader = sql.Identifier(ETL_ROLE), sql.Identifier(READER_ROLE)
    with connect(config.admin_url, autocommit=True) as conn, conn.cursor() as cur:
        for role, name, password in (
            (etl, ETL_ROLE, config.etl_password),
            (reader, READER_ROLE, config.reader_password),
        ):
            # A hosted admin login is no superuser: it may not name these on an existing role.
            statement = (
                "ALTER ROLE {} LOGIN PASSWORD {}"
                if _exists(cur, "SELECT 1 FROM pg_roles WHERE rolname = %s", name)
                else "CREATE ROLE {} LOGIN PASSWORD {}"
                " NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS"
            )
            cur.execute(sql.SQL(statement).format(role, sql.Literal(password)))
        # Nor may it create a database for a role it does not belong to.
        cur.execute(sql.SQL("GRANT {} TO CURRENT_USER WITH INHERIT TRUE, SET TRUE").format(etl))
        if not _exists(cur, "SELECT 1 FROM pg_database WHERE datname = %s", config.warehouse_db):
            cur.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(database, etl))
        cur.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(database))
        cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(database, reader))
        for setting, value in (
            ("default_transaction_read_only", "on"),
            ("statement_timeout", READER_TIMEOUT),
            # A forgotten transaction would block the next publication.
            ("idle_in_transaction_session_timeout", READER_TIMEOUT),
            ("search_path", LIVE),
        ):
            cur.execute(
                sql.SQL("ALTER ROLE {} IN DATABASE {} SET {} = {}").format(
                    reader, database, sql.Identifier(setting), sql.Literal(value)
                )
            )
    with connect(config.etl_dsn) as conn, conn.cursor() as cur:
        cur.execute(AUDIT_DDL)
        cur.execute(sql.SQL("GRANT USAGE ON SCHEMA audit TO {}").format(reader))
        cur.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA audit TO {}").format(reader))


# Loading -----------------------------------------------------------------------------


def _pg_type(kind: pa.DataType) -> str:
    if pa.types.is_decimal(kind):
        return f"numeric({kind.precision}, {kind.scale})"
    if pa.types.is_timestamp(kind):
        return "timestamptz"
    if pa.types.is_date(kind):
        return "date"
    if pa.types.is_boolean(kind):
        return "boolean"
    if pa.types.is_integer(kind):
        return "bigint"
    return "text"


def _as_csv(data: pa.Table) -> io.StringIO:
    """Rows for COPY; NULL is an empty unquoted field, an empty string is quoted."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_NOTNULL)
    writer.writerows(zip(*(column.to_pylist() for column in data.columns), strict=True))
    buffer.seek(0)
    return buffer


def load_raw(conn, lake: Path) -> dict[str, int]:
    """Replace the `raw` tables with the current silver tables, in one transaction."""
    counts = {}
    with conn.cursor() as cur:
        for table in SILVER:
            data = read_delta(silver_path(lake, table.name))
            target = sql.Identifier("raw", table.name)
            columns = sql.SQL(", ").join(
                sql.SQL("{} {}").format(sql.Identifier(f.name), sql.SQL(_pg_type(f.type)))
                for f in data.schema
            )
            cur.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(target, columns))
            cur.execute(sql.SQL("TRUNCATE {}").format(target))
            cur.copy_expert(
                sql.SQL("COPY {} FROM STDIN WITH (FORMAT csv)").format(target).as_string(cur),
                _as_csv(data),
            )
            counts[table.name] = data.num_rows
    return counts


# Publishing --------------------------------------------------------------------------


def _build_tables(cur) -> dict[str, bool]:
    """{table: does it carry a department}"""
    cur.execute(
        """
        SELECT t.table_name, bool_or(c.column_name = %s)
        FROM information_schema.tables t
        JOIN information_schema.columns c USING (table_schema, table_name)
        WHERE t.table_schema = %s GROUP BY t.table_name
        """,
        (SCOPED_COLUMN, BUILD),
    )
    return dict(cur.fetchall())


def _restrict(cur, table: str) -> None:
    """Row-level security: without a scope set by the API, the reader sees no rows."""
    target = sql.Identifier(BUILD, table)
    cur.execute(sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(target))
    cur.execute(
        sql.SQL(
            "CREATE POLICY department_scope ON {} FOR SELECT TO {} USING ("
            " current_setting('app.scope', true) = 'university' OR"
            " (current_setting('app.scope', true) = 'department' AND"
            "  (department_id = current_setting('app.department_id', true)"
            "   OR department_id IS NULL)))"
        ).format(target, sql.Identifier(READER_ROLE))
    )


def publish(conn) -> dict[str, int]:
    """Swap the freshly built and tested star schema in, all at once."""
    counts = {}
    with conn.cursor() as cur:
        # Give up rather than queue behind a stuck reader and block everyone else.
        cur.execute(sql.SQL("SET LOCAL lock_timeout = {}").format(sql.Literal(SWAP_TIMEOUT)))
        tables = _build_tables(cur)
        unscoped = [t for t, scoped in tables.items() if t.startswith("fct_") and not scoped]
        if not tables or unscoped:
            raise RuntimeError(f"nothing to publish, or facts without a department: {unscoped}")
        for table, scoped in sorted(tables.items()):
            if scoped:
                _restrict(cur, table)
            cur.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(BUILD, table)))
            counts[table] = cur.fetchone()[0]
        reader = sql.Identifier(READER_ROLE)
        build, live, old = (sql.Identifier(s) for s in (BUILD, LIVE, OLD))
        cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(build, reader))
        cur.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(build, reader))
        cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(old))
        if _exists(cur, "SELECT 1 FROM pg_namespace WHERE nspname = %s", LIVE):
            cur.execute(sql.SQL("ALTER SCHEMA {} RENAME TO {}").format(live, old))
        cur.execute(sql.SQL("ALTER SCHEMA {} RENAME TO {}").format(build, live))
        cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(old))
    return counts
