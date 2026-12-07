"""Application settings loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ASYNC_DRIVER_PREFIX = "postgresql+asyncpg://"
MIN_SECRET_LENGTH = 32

MEBIBYTE = 1024 * 1024


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Facility Issue Management API"
    app_env: Literal["local", "test", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Database
    database_url: str
    db_echo: bool = False
    db_connect_timeout_seconds: float = 5.0

    # HTTP
    cors_origins: Annotated[list[str], NoDecode] = []

    # Authentication
    jwt_secret: SecretStr  # required; never defaulted
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_ttl_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_ttl_days: int = Field(default=7, ge=1, le=30)
    cookie_secure: bool | None = None  # defaults to True outside local/test
    login_rate_limit_attempts: int = Field(default=5, ge=1)
    login_rate_limit_window_seconds: int = Field(default=900, ge=1)

    # Object storage (local filesystem; see ADR-005)
    local_storage_root: str = "/data/objects"
    signed_url_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    upload_max_bytes: int = Field(default=10 * MEBIBYTE, ge=1024)
    upload_max_images_per_issue: int = Field(default=10, ge=1, le=50)
    upload_max_pending_per_user: int = Field(default=20, ge=1)
    upload_pending_ttl_hours: int = Field(default=24, ge=1)

    # Workflow
    delay_threshold_days: int = Field(default=7, ge=1)

    @field_validator("database_url")
    @classmethod
    def require_async_driver(cls, value: str) -> str:
        if not value.startswith(ASYNC_DRIVER_PREFIX):
            raise ValueError(f"DATABASE_URL must start with '{ASYNC_DRIVER_PREFIX}'")
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("jwt_secret")
    @classmethod
    def require_strong_secret(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < MIN_SECRET_LENGTH:
            raise ValueError(f"JWT_SECRET must be at least {MIN_SECRET_LENGTH} characters")
        return value

    @property
    def is_development(self) -> bool:
        return self.app_env in ("local", "test")

    @property
    def secure_cookies(self) -> bool:
        return self.cookie_secure if self.cookie_secure is not None else not self.is_development


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
