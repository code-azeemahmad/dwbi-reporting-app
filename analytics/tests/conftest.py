"""End-to-end fixtures: a small copy of the application's tables in throwaway databases.

Only databases named `pipeline_test_*` on the local server are created and dropped. The
warehouse logins are shared by the whole server, so their real passwords are kept.
"""

import os
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import pytest
from psycopg2 import sql

from pipeline import warehouse
from pipeline.config import Config

SOURCE_DB, WAREHOUSE_DB = "pipeline_test_source", "pipeline_test_warehouse"
SCHEMA_SQL = (Path(__file__).parent / "source_schema.sql").read_text()


def _with_database(url: str, name: str) -> str:
    return urlunsplit(urlsplit(url)._replace(path=f"/{name}", query=""))


def _drop(admin_url: str) -> None:
    with warehouse.connect(admin_url, autocommit=True) as conn, conn.cursor() as cur:
        for name in (SOURCE_DB, WAREHOUSE_DB):
            cur.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
            )


@pytest.fixture(scope="module")
def config(tmp_path_factory: pytest.TempPathFactory):
    if not os.environ.get("WAREHOUSE_ADMIN_URL"):
        pytest.skip("WAREHOUSE_ADMIN_URL not set; run inside Docker Compose")
    base = Config.from_env()
    if base.warehouse_host != "db":
        pytest.exit("The tests create and drop databases: use the local db service only", 2)
    root = tmp_path_factory.mktemp("pipeline")
    (root / "sources").mkdir()
    _drop(base.admin_url)
    with warehouse.connect(base.admin_url, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(SOURCE_DB)))
    config = replace(
        base,
        source_url=_with_database(base.admin_url, SOURCE_DB),
        warehouse_db=WAREHOUSE_DB,
        lake=root / "lake",
        csv_sources=root / "sources",
        dbt_target=root / "dbt",
    )
    with warehouse.connect(config.source_url) as conn, conn.cursor() as cur:
        cur.execute(SCHEMA_SQL)
    yield config
    _drop(base.admin_url)
