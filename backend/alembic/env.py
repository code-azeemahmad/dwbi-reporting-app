import asyncio
from logging.config import fileConfig

from sqlalchemy import pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

import app.models  # noqa: F401  (registers models on Base.metadata)
from alembic import context
from app.core.config import get_settings
from app.db.base import DB_SCHEMA, Base

MIGRATION_CONNECT_TIMEOUT_SECONDS = 30
MIGRATION_COMMAND_TIMEOUT_SECONDS = 600  # one statement; data migrations can be slow

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# The database URL always comes from application settings (DATABASE_URL),
# never from alembic.ini, so credentials stay out of version control.
# '%' is escaped because Alembic's config uses configparser interpolation.
# Tests may inject a URL via config.set_main_option before invoking Alembic.
if not config.get_main_option("sqlalchemy.url"):
    config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))

# Import model modules in app/models/__init__.py so autogenerate sees them.
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=_include_name,
        version_table_schema=DB_SCHEMA,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def _include_name(name: str | None, type_: str, parent_names: object) -> bool:
    """Restrict autogenerate to this app's schema; other apps share the database."""
    if type_ == "schema":
        return name == DB_SCHEMA
    return True


def do_run_migrations(connection: Connection) -> None:
    # The version table lives in DB_SCHEMA, so the schema must exist before Alembic runs.
    connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{DB_SCHEMA}"'))
    connection.commit()
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_schemas=True,
        include_name=_include_name,
        version_table_schema=DB_SCHEMA,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        # Fail instead of hanging start-up forever when the network path to a remote
        # database drops mid-migration (seen with Supabase from the dev machine).
        connect_args={
            "timeout": MIGRATION_CONNECT_TIMEOUT_SECONDS,
            "command_timeout": MIGRATION_COMMAND_TIMEOUT_SECONDS,
        },
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
