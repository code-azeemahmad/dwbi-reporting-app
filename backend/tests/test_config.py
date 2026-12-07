import pytest
from pydantic import ValidationError

from tests.conftest import make_settings


def test_cors_origins_parsed_from_comma_separated_string() -> None:
    settings = make_settings(cors_origins="http://a.test, http://b.test ,")

    assert settings.cors_origins == ["http://a.test", "http://b.test"]


def test_database_url_must_use_asyncpg_driver() -> None:
    with pytest.raises(ValidationError):
        make_settings(database_url="postgresql://user:pw@localhost/db")


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import Settings

    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="y" * 40)


def test_jwt_secret_must_be_long_enough() -> None:
    with pytest.raises(ValidationError):
        make_settings(jwt_secret="short")


def test_invalid_app_env_rejected() -> None:
    with pytest.raises(ValidationError):
        make_settings(app_env="banana")


def test_cookies_secure_by_default_outside_development() -> None:
    assert make_settings(app_env="production").secure_cookies is True
    assert make_settings(app_env="local").secure_cookies is False
