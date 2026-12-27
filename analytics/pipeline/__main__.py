"""Commands:

run                      refresh everything: lake, lakehouse, vault, star schema
status                   the last runs
history TABLE            versions of a silver table (time travel)
query SQL [--version N]  SQL over the lakehouse, optionally as of an older version
docs                     HTML documentation with the lineage graph
"""

import argparse
import logging
import sys
from datetime import UTC, datetime

from pipeline import dbt, silver, warehouse
from pipeline.config import Config, ConfigError
from pipeline.run import RunInProgressError, run

STATUS_SQL = """
SELECT r.run_id, r.status, round(extract(epoch FROM finished_at - started_at)) || ' s',
       (SELECT count(*) FROM audit.test_result t WHERE t.run_id = r.run_id AND status = 'pass')
         || ' tests passed', coalesce(r.error, '')
FROM audit.pipeline_run r ORDER BY started_at DESC LIMIT 10
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pipeline", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "status", "docs"):
        sub.add_parser(name)
    sub.add_parser("history").add_argument("table", choices=[t.name for t in silver.SILVER])
    query = sub.add_parser("query")
    query.add_argument("sql")
    query.add_argument("--version", type=int)
    return parser


def _execute(args: argparse.Namespace, config: Config) -> None:
    if args.command == "run":
        print(f"run {run(config)} succeeded")
    elif args.command == "status":
        with warehouse.connect(config.etl_dsn) as conn, conn.cursor() as cur:
            cur.execute(STATUS_SQL)
            for row in cur.fetchall():
                print("  ".join(str(value) for value in row))
    elif args.command == "docs":
        print(f"wrote {dbt.docs(config, datetime.now(UTC))}")
    elif args.command == "history":
        for entry in silver.history(config.lake, args.table):
            at = datetime.fromtimestamp(entry["timestamp"] / 1000, UTC)
            print(f"version {entry['version']}  {at:%Y-%m-%d %H:%M:%S}  run {entry.get('run_id')}")
    elif args.command == "query":
        print(silver.query(config.lake, args.sql, args.version))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    args = _parser().parse_args()
    try:
        _execute(args, Config.from_env())
    except (ConfigError, RunInProgressError, dbt.DbtError, silver.QualityError) as exc:
        sys.exit(f"error: {exc}")


if __name__ == "__main__":
    main()
