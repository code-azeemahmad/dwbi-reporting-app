"""Bronze layer, the data lake: every run keeps its own untouched copy of each source.

    lake/bronze/app/<table>/run_id=<run>/full.parquet   (or increment.parquet)
    lake/bronze/files/<table>/run_id=<run>/<original name>.csv

Status changes are never edited, so only new ones are fetched. The total is compared with
the source, and everything is fetched again when it does not add up.
"""

import logging
import shutil
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from pipeline.app_source import (
    TABLES,
    SourceTable,
    count_events,
    read_table,
    snapshot,
    snapshot_time,
)
from pipeline.config import Config

# CSV source -> the files that belong to it, in the drop folder.
CSV_PATTERNS = {"room_register": "room_register_*.csv", "work_orders": "work_orders*.csv"}
EVENTS = "issue_status_history"
# A change can be committed a little after its timestamp, so recent ones are read again.
OVERLAP = timedelta(days=1)
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Ingested:
    taken_at: datetime  # the moment the data describes
    counts: dict[str, int]  # rows per table, files per CSV source


def app_folder(lake: Path, table: str, run_id: str) -> Path:
    return lake / "bronze" / "app" / table / f"run_id={run_id}"


def csv_folder(lake: Path, table: str, run_id: str) -> Path:
    return lake / "bronze" / "files" / table / f"run_id={run_id}"


def _new_events(
    conn, table: SourceTable, hash_key: str, known: pa.Table | None, issues: pa.Table
) -> pa.Table | None:
    """Events since the last run, or None when a full copy is needed."""
    if known is None or known.num_rows == 0:
        return None
    since = pc.max(known["changed_at"]).as_py() - OVERLAP
    new = read_table(conn, table, hash_key, since)
    still_there = known.filter(pc.is_in(known["issue_number"], issues["issue_number"]))
    total = len({*still_there["event_id"].to_pylist(), *new["id"].to_pylist()})
    if total != count_events(conn):
        logger.info("bronze: status history does not add up, copying all of it")
        return None
    return new


def _read_app(
    config: Config, known_events: pa.Table | None
) -> tuple[datetime, dict[str, pa.Table], bool]:
    """The moment, every table as of then, and whether the events are only the new ones."""
    copies: dict[str, pa.Table] = {}
    partial = False
    with snapshot(config.source_url) as conn:
        taken_at = snapshot_time(conn)
        for table in TABLES:  # issues come before their events
            data = None
            if table.name == EVENTS:
                data = _new_events(conn, table, config.hash_key, known_events, copies["issues"])
                partial = data is not None
            if data is None:
                data = read_table(conn, table, config.hash_key)
            copies[table.name] = data
    return taken_at, copies, partial


def _copy_files(config: Config, run_id: str) -> dict[str, int]:
    counts = {}
    for name, pattern in CSV_PATTERNS.items():
        folder = csv_folder(config.lake, name, run_id)
        folder.mkdir(parents=True)
        files = sorted(config.csv_sources.glob(pattern))
        for file in files:
            shutil.copyfile(file, folder / file.name)
        counts[f"files/{name}"] = len(files)
    return counts


def ingest(config: Config, run_id: str, known_events: pa.Table | None = None) -> Ingested:
    """Copy all sources into the lake."""
    taken_at, copies, partial = _read_app(config, known_events)
    counts = {}
    for name, data in copies.items():
        folder = app_folder(config.lake, name, run_id)
        folder.mkdir(parents=True)
        file = "increment.parquet" if partial and name == EVENTS else "full.parquet"
        pq.write_table(data, folder / file)
        counts[f"app/{name}"] = data.num_rows
    return Ingested(taken_at, counts | _copy_files(config, run_id))
