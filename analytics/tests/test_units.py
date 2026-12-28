from pathlib import Path

import pyarrow as pa
import pytest

from pipeline import silver
from pipeline.app_source import TABLES, pseudonym
from pipeline.config import Config, ConfigError, libpq_url

PRIVATE_COLUMNS = {
    *("email", "full_name", "hashed_password", "title", "description"),
    *("reason", "justification", "content", "token_hash", "object_key"),
}


def test_the_allowlist_has_no_private_columns() -> None:
    for table in TABLES:
        assert not PRIVATE_COLUMNS & set(table.columns), table.name


def test_app_urls_are_converted_for_libpq() -> None:
    url = "postgresql+asyncpg://u.ref:p%40ss@host:5432/postgres?ssl=require"
    assert libpq_url(url) == "postgresql://u.ref:p%40ss@host:5432/postgres?sslmode=require"


@pytest.mark.parametrize(
    ("query", "expected"),
    [("?sslmode=require", "require"), ("?ssl=require", "require"), ("", "prefer")],
)
def test_the_warehouse_logins_use_the_admin_urls_encryption(
    monkeypatch: pytest.MonkeyPatch, query: str, expected: str
) -> None:
    monkeypatch.setenv("SOURCE_DATABASE_URL", "postgresql://u:p@db/app")
    monkeypatch.setenv("WAREHOUSE_ADMIN_URL", f"postgresql://u:p@warehouse.example.com/x{query}")
    for name in ("WAREHOUSE_ETL_PASSWORD", "WAREHOUSE_READER_PASSWORD", "ANALYTICS_HASH_KEY"):
        monkeypatch.setenv(name, "x" * 16)

    config = Config.from_env()

    assert config.warehouse_sslmode == expected
    assert f"sslmode={expected}" in config.etl_dsn


def test_pseudonyms_are_stable_and_depend_on_the_key() -> None:
    assert pseudonym("a", "key-1") == pseudonym("a", "key-1")
    assert len({pseudonym("a", "key-1"), pseudonym("b", "key-1"), pseudonym("a", "key-2")}) == 3


def test_missing_and_short_secrets_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATABASE_URL", "postgresql://u:p@db/app")
    monkeypatch.setenv("WAREHOUSE_ADMIN_URL", "postgresql://u:p@db/app")
    monkeypatch.setenv("WAREHOUSE_ETL_PASSWORD", "too-short")
    with pytest.raises(ConfigError, match="WAREHOUSE_ETL_PASSWORD must be at least") as error:
        Config.from_env()
    assert "too-short" not in str(error.value)


def test_secrets_are_not_printed_with_the_config(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "a-very-secret-value"
    monkeypatch.setenv("SOURCE_DATABASE_URL", f"postgresql://u:{secret}@db/app")
    monkeypatch.setenv("WAREHOUSE_ADMIN_URL", f"postgresql://u:{secret}@db/app")
    for name in ("WAREHOUSE_ETL_PASSWORD", "WAREHOUSE_READER_PASSWORD", "ANALYTICS_HASH_KEY"):
        monkeypatch.setenv(name, secret)
    assert secret not in repr(Config.from_env())


def test_a_version_is_written_only_for_real_changes(tmp_path: Path) -> None:
    path = tmp_path / "table"
    first = pa.table({"id": [1, 2]})
    with_new_column = pa.table({"id": [1, 2], "note": ["a", "b"]})

    written = [
        silver._write_if_changed(path, data, "run")
        for data in (first, first, with_new_column, with_new_column)
    ]

    assert written == [True, False, True, False]
    assert silver.read_delta(path).equals(with_new_column)
    assert silver.read_delta(path, version=0).equals(first)
