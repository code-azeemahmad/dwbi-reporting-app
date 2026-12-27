"""One pipeline run: ingest, refine, load, build, test, publish. Everything is recorded."""

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from psycopg2.extras import execute_values

from pipeline import bronze, dbt, silver, warehouse
from pipeline.config import Config

logger = logging.getLogger(__name__)
ERROR_LENGTH = 500


class RunInProgressError(Exception):
    """Another run holds the lock."""


class Audit:
    """Records a run in the `audit` schema, in its own transactions so failures are kept."""

    def __init__(self, conn, run_id: str, started_at: datetime) -> None:
        self._conn, self._run_id, self._position = conn, run_id, 0
        self._execute(
            "INSERT INTO audit.pipeline_run (run_id, started_at, status)"
            " VALUES (%s, %s, 'running')",
            (run_id, started_at),
        )

    def _execute(self, statement: str, values: tuple) -> None:
        with self._conn.cursor() as cur:
            cur.execute(statement, values)

    def step(
        self, layer: str, name: str, rows: int | None, seconds: float | None, quarantined: int = 0
    ) -> None:
        self._position += 1
        self._execute(
            "INSERT INTO audit.run_step VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (self._run_id, self._position, layer, name, rows, quarantined, seconds),
        )

    def tests(self, results: list[dbt.DbtResult]) -> None:
        rows = [(self._run_id, r.name, r.status, r.failures) for r in results if r.kind == "test"]
        with self._conn.cursor() as cur:
            execute_values(cur, "INSERT INTO audit.test_result VALUES %s", rows)

    def finish(self, status: str, error: str | None = None) -> None:
        self._execute(
            "UPDATE audit.pipeline_run SET status = %s, error = %s, finished_at = now()"
            " WHERE run_id = %s",
            (status, error, self._run_id),
        )


@contextmanager
def _single_run(config: Config) -> Iterator:
    """The audit connection, which also holds the lock until it closes."""
    with warehouse.connect(config.etl_dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(%s)", (warehouse.RUN_LOCK,))
            if not cur.fetchone()[0]:
                raise RunInProgressError("Another pipeline run is in progress")
            # Holding the lock means no run is active: a leftover one was interrupted.
            cur.execute(
                "UPDATE audit.pipeline_run SET status = 'failed', finished_at = now(),"
                " error = 'interrupted' WHERE status = 'running'"
            )
        yield conn


def _execute(config: Config, run_id: str, audit: Audit) -> None:
    clock = time.monotonic()

    def lap() -> float:
        nonlocal clock
        previous, clock = clock, time.monotonic()
        return clock - previous

    ingested = bronze.ingest(config, run_id, silver.known_events(config.lake))
    # Each layer's time is recorded on its first row.
    for n, (name, rows) in enumerate(ingested.counts.items()):
        audit.step("bronze", name, rows, lap() if n == 0 else None)
    logger.info("bronze: raw copies written")

    for n, (name, info) in enumerate(silver.refine(config.lake, run_id).items()):
        audit.step("silver", name, info["rows"], lap() if n == 0 else None, info["quarantined"])
    logger.info("silver: Delta tables checked")

    with warehouse.connect(config.etl_dsn) as conn:
        for n, (name, rows) in enumerate(warehouse.load_raw(conn, config.lake).items()):
            audit.step("raw", name, rows, lap() if n == 0 else None)
    logger.info("warehouse: raw tables loaded")

    passed, results = dbt.build(config, run_id, ingested.taken_at)
    audit.tests(results)
    for result in results:
        if result.kind == "model":
            audit.step("dbt", result.name, None, result.seconds)
    lap()
    if not passed:
        bad = [r.name for r in results if r.status in {"error", "fail"}]
        raise dbt.DbtError(f"not published, failed: {', '.join(bad)}")
    logger.info("dbt: vault and star schema built, tests passed")

    with warehouse.connect(config.etl_dsn) as conn:
        for n, (name, rows) in enumerate(warehouse.publish(conn).items()):
            audit.step("mart", name, rows, lap() if n == 0 else None)
    logger.info("star schema published")


def run(config: Config) -> str:
    """Refresh the warehouse from the sources. Returns the run id; raises when it failed."""
    warehouse.initialise(config)
    started_at = datetime.now(UTC)
    run_id = started_at.strftime("%Y%m%dT%H%M%S%fZ")
    with _single_run(config) as conn:
        audit = Audit(conn, run_id, started_at)
        try:
            _execute(config, run_id, audit)
        except BaseException as exc:
            # Connection errors can name hosts and users: only our own messages are kept.
            known = isinstance(exc, (dbt.DbtError, silver.QualityError))
            audit.finish("failed", str(exc)[:ERROR_LENGTH] if known else type(exc).__name__)
            raise
        audit.finish("succeeded")
    return run_id
