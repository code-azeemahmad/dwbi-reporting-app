"""Application settings loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ASYNC_DRIVER_PREFIX = "postgresql+asyncpg://"
MIN_SECRET_LENGTH = 32

MEBIBYTE = 1024 * 1024
# The Supabase instance is shared; this app's buckets must carry its prefix.
SUPABASE_BUCKET_PREFIX = "dwbi_project-"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Facility Issue Management API"
    app_env: Literal["local", "test", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Database
    database_url: str
    db_echo: bool = False
    # Covers a remote pooler's TLS + SCRAM handshake (measured 4-14 s to Supabase from
    # here). Paid only when the pool opens a new connection; local connects are instant.
    db_connect_timeout_seconds: float = Field(default=20.0, gt=0, le=60)
    # Give up on a query with no reply: a dropped network path to a remote database
    # otherwise leaves the request waiting forever.
    db_command_timeout_seconds: float = Field(default=30.0, gt=0, le=600)
    # Kept-open connections, so page loads (several parallel requests) never wait for a
    # new remote connection. Stay within the database pooler's client limit.
    db_pool_size: int = Field(default=8, ge=1, le=50)
    db_max_overflow: int = Field(default=4, ge=0, le=50)
    # A connection reused within this many seconds skips the health check (one remote
    # round-trip); one idle longer is checked and replaced if the server dropped it.
    db_ping_after_idle_seconds: float = Field(default=30.0, ge=0, le=3600)
    # Open the pool's connections in the background at start-up.
    db_pool_warmup: bool = True

    # Data warehouse for the analytics pages (ADR-017): the read-only login. Optional;
    # without it only those pages are unavailable.
    warehouse_database_url: SecretStr | None = None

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
    # A session ends after this long without use, and in any case refresh_token_ttl_days
    # after sign-in (absolute lifetime).
    session_idle_timeout_hours: int = Field(default=72, ge=1, le=720)

    # One-time email codes (teacher sign-up, password reset)
    otp_ttl_minutes: int = Field(default=10, ge=2, le=60)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)
    otp_resend_cooldown_seconds: int = Field(default=60, ge=0, le=600)
    # Code requests and checks allowed per client IP per login_rate_limit_window_seconds.
    # Generous because a campus network may put many teachers behind one IP; the
    # per-address resend cooldown is what stops one inbox being flooded.
    otp_request_rate_limit: int = Field(default=30, ge=1)
    otp_verify_rate_limit: int = Field(default=60, ge=1)
    # Code emails per recipient address per window, across sign-up, resend and reset.
    otp_email_rate_limit: int = Field(default=5, ge=1)

    # Object storage: local filesystem (ADR-005) or a private Supabase Storage bucket
    storage_backend: Literal["local", "supabase"] = "local"
    local_storage_root: str = "/data/objects"
    supabase_url: str | None = None  # e.g. https://<project-ref>.supabase.co
    supabase_secret_key: SecretStr | None = None  # server-only; never sent to the browser
    supabase_storage_bucket: str = "dwbi_project-images"
    signed_url_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    upload_max_bytes: int = Field(default=10 * MEBIBYTE, ge=1024)
    upload_max_pending_per_user: int = Field(default=20, ge=1)
    upload_pending_ttl_hours: int = Field(default=24, ge=1)

    # Workflow
    delay_threshold_days: int = Field(default=7, ge=1)

    # Assistants (ADR-025). "gemini" sends questions and spoken reports to Google; "ollama"
    # keeps them on this computer. The provider never changes by itself.
    ai_provider: Literal["none", "ollama", "gemini"] = "none"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:0.6b"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    # For one try. On Vercel the whole request has 60 seconds.
    ai_timeout_seconds: float = Field(default=50.0, gt=0, le=300)
    # Per person, in the window below.
    ai_rate_limit: int = Field(default=30, ge=1)
    ai_rate_limit_window_seconds: int = Field(default=600, ge=1)

    # Email for key events (off unless SMTP_HOST is set). Sent after the database commit.
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str | None = None  # e.g. "Facility Issues <no-reply@example.edu>"
    smtp_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    # Base URL of the web app for links in emails; defaults to the first CORS origin.
    app_public_url: str | None = None

    @field_validator("database_url")
    @classmethod
    def require_async_driver(cls, value: str) -> str:
        if not value.startswith(ASYNC_DRIVER_PREFIX):
            raise ValueError(f"DATABASE_URL must start with '{ASYNC_DRIVER_PREFIX}'")
        return value

    @field_validator("warehouse_database_url")
    @classmethod
    def require_async_warehouse_driver(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value():
            return None
        if not value.get_secret_value().startswith(ASYNC_DRIVER_PREFIX):
            raise ValueError(f"WAREHOUSE_DATABASE_URL must start with '{ASYNC_DRIVER_PREFIX}'")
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

    @model_validator(mode="after")
    def require_supabase_settings(self) -> "Settings":
        if self.storage_backend != "supabase":
            return self
        if not self.supabase_url or not self.supabase_url.startswith("https://"):
            raise ValueError("SUPABASE_URL must be an https:// URL when STORAGE_BACKEND=supabase")
        if self.supabase_secret_key is None or not self.supabase_secret_key.get_secret_value():
            raise ValueError("SUPABASE_SECRET_KEY is required when STORAGE_BACKEND=supabase")
        if not self.supabase_storage_bucket.startswith(SUPABASE_BUCKET_PREFIX):
            raise ValueError(f"SUPABASE_STORAGE_BUCKET must start with '{SUPABASE_BUCKET_PREFIX}'")
        return self

    @model_validator(mode="after")
    def require_smtp_settings(self) -> "Settings":
        if not self.smtp_host:
            return self
        if not self.smtp_from:
            raise ValueError("SMTP_FROM is required when SMTP_HOST is set")
        if self.smtp_security == "none" and self.app_env == "production":
            raise ValueError("SMTP_SECURITY=none is not allowed in production")
        return self

    @model_validator(mode="after")
    def require_gemini_key(self) -> "Settings":
        if self.ai_provider != "gemini":
            return self
        if self.gemini_api_key is None or not self.gemini_api_key.get_secret_value():
            raise ValueError("GEMINI_API_KEY is required when AI_PROVIDER=gemini")
        return self

    @property
    def is_development(self) -> bool:
        return self.app_env in ("local", "test")

    @property
    def secure_cookies(self) -> bool:
        return self.cookie_secure if self.cookie_secure is not None else not self.is_development


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
