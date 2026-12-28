"""Runs dbt, which builds and tests the data vault and the star schema."""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime

from pipeline.config import Config

TIMEOUT_SECONDS = 900
OUTPUT_TAIL = 3000


class DbtError(Exception):
    """A model or a test failed."""


@dataclass(frozen=True)
class DbtResult:
    kind: str  # "model" or "test"
    name: str
    status: str
    failures: int | None
    seconds: float


def _run(config: Config, args: list[str]) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "DBT_TARGET_PATH": str(config.dbt_target),
        "DBT_LOG_PATH": str(config.dbt_target / "logs"),
        "DBT_PROFILES_DIR": str(config.dbt_dir),
        "WAREHOUSE_HOST": config.warehouse_host,
        "WAREHOUSE_PORT": str(config.warehouse_port),
        "WAREHOUSE_DB": config.warehouse_db,
        "WAREHOUSE_ETL_PASSWORD": config.etl_password,
        "WAREHOUSE_SSLMODE": config.warehouse_sslmode,
    }
    return subprocess.run(  # noqa: S603 (fixed program, no shell)
        [sys.executable, "-m", "dbt.cli.main", *args],
        cwd=config.dbt_dir,
        env=env,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


def _variables(config: Config, run_id: str, snapshot_at: datetime) -> list[str]:
    values = {
        "run_id": run_id,
        "load_date": snapshot_at.isoformat(),
        "delay_days": config.delay_days,
    }
    return ["--vars", json.dumps(values)]


def build(config: Config, run_id: str, snapshot_at: datetime) -> tuple[bool, list[DbtResult]]:
    """Build and test everything. Returns whether all of it passed, and each result."""
    results_file = config.dbt_target / "run_results.json"
    results_file.unlink(missing_ok=True)
    done = _run(config, ["build", *_variables(config, run_id, snapshot_at)])
    if not results_file.exists():
        raise DbtError(f"dbt did not start:\n{(done.stdout + done.stderr)[-OUTPUT_TAIL:]}")
    results = [
        DbtResult(
            kind=item["unique_id"].split(".")[0],
            name=item["unique_id"].split(".")[2],
            status=item["status"],
            failures=item["failures"],
            seconds=item["execution_time"],
        )
        for item in json.loads(results_file.read_text())["results"]
    ]
    if done.returncode != 0:
        print(done.stdout[-OUTPUT_TAIL:], file=sys.stderr)
    return done.returncode == 0, results


def docs(config: Config, snapshot_at: datetime) -> str:
    """One self-contained HTML page with every table, its description and the lineage graph."""
    done = _run(config, ["docs", "generate", "--static", *_variables(config, "docs", snapshot_at)])
    if done.returncode != 0:
        raise DbtError(done.stdout[-OUTPUT_TAIL:])
    return str(config.dbt_target / "static_index.html")
