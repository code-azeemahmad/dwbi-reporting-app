"""Declarative base shared by all ORM models (imported by Alembic for autogenerate)."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# All of this app's objects live in one schema: the Supabase instance is shared with
# other applications, so nothing may be created in `public`.
DB_SCHEMA = "dwbi_project"

# Deterministic constraint names keep Alembic migrations stable and reviewable.
NAMING_CONVENTION = {
    # table_name + column_0_name, not column_0_label: the label would include the schema.
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(schema=DB_SCHEMA, naming_convention=NAMING_CONVENTION)
