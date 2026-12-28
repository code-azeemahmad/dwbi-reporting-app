"""Pipeline settings, read from the environment (see compose.yaml)."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from psycopg2.extensions import make_dsn

MIN_SECRET_LENGTH = 16
ETL_ROLE = "warehouse_etl"
READER_ROLE = "warehouse_reader"


class ConfigError(Exception):
    """A setting is missing or unusable; the message never contains its value."""


def libpq_url(url: str) -> str:
    """The app's asyncpg-style URL in the form libpq understands."""
    parts = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
    query = [("sslmode" if k == "ssl" else k, v) for k, v in parse_qsl(parts.query)]
    return urlunsplit(parts._replace(query=urlencode(query)))


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ConfigError(f"{name} is not set; see .env.example")
    return value


def _secret(name: str) -> str:
    value = _required(name)
    if len(value) < MIN_SECRET_LENGTH:
        raise ConfigError(f"{name} must be at least {MIN_SECRET_LENGTH} characters")
    return value


@dataclass(frozen=True)
class Config:
    source_url: str = field(repr=False)
    # A login that may create the warehouse database and its roles.
    admin_url: str = field(repr=False)
    warehouse_host: str
    warehouse_port: int
    warehouse_db: str
    etl_password: str = field(repr=False)
    reader_password: str = field(repr=False)
    hash_key: str = field(repr=False)
    lake: Path
    csv_sources: Path
    dbt_dir: Path
    dbt_target: Path  # compiled SQL and results
    delay_days: int = 7
    warehouse_sslmode: str = "prefer"

    @property
    def etl_dsn(self) -> str:
        return make_dsn(
            host=self.warehouse_host,
            port=self.warehouse_port,
            dbname=self.warehouse_db,
            user=ETL_ROLE,
            password=self.etl_password,
            sslmode=self.warehouse_sslmode,
        )

    @classmethod
    def from_env(cls) -> "Config":
        root = Path(__file__).resolve().parents[1]
        admin_url = libpq_url(_required("WAREHOUSE_ADMIN_URL"))
        admin = urlsplit(admin_url)
        return cls(
            source_url=libpq_url(_required("SOURCE_DATABASE_URL")),
            admin_url=admin_url,
            warehouse_host=admin.hostname or "db",
            warehouse_port=admin.port or 5432,
            warehouse_db=os.environ.get("WAREHOUSE_DB") or "warehouse",
            etl_password=_secret("WAREHOUSE_ETL_PASSWORD"),
            reader_password=_secret("WAREHOUSE_READER_PASSWORD"),
            hash_key=_secret("ANALYTICS_HASH_KEY"),
            lake=Path(os.environ.get("LAKE_ROOT") or root / "lake"),
            csv_sources=Path(os.environ.get("CSV_SOURCES_ROOT") or "/sources"),
            dbt_dir=root / "dbt",
            dbt_target=root / "dbt" / "target",
            delay_days=int(os.environ.get("DELAY_THRESHOLD_DAYS") or 7),
            warehouse_sslmode=dict(parse_qsl(admin.query)).get("sslmode", "prefer"),
        )
