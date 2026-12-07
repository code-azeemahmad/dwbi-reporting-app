"""The database lives entirely in the dwbi_project schema, with RLS on every table.

The Supabase instance is shared with other applications: nothing may be created in
`public`, and every table must deny Supabase's client roles (see the RLS migration).
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import DB_SCHEMA, Base

DENY_POLICY = "deny_all_client_roles"


async def test_every_model_table_is_in_the_app_schema(db: AsyncSession) -> None:
    rows = await db.execute(
        text("SELECT tablename FROM pg_tables WHERE schemaname = :s"), {"s": DB_SCHEMA}
    )
    in_db = {r[0] for r in rows}

    assert {t.name for t in Base.metadata.sorted_tables} <= in_db
    assert all(t.schema == DB_SCHEMA for t in Base.metadata.sorted_tables)


async def test_no_app_objects_are_created_in_public(db: AsyncSession) -> None:
    tables = await db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))

    assert list(tables) == []


async def test_alembic_version_table_is_in_the_app_schema(db: AsyncSession) -> None:
    found = await db.scalar(
        text("SELECT 1 FROM pg_tables WHERE schemaname = :s AND tablename = 'alembic_version'"),
        {"s": DB_SCHEMA},
    )
    assert found == 1


async def test_every_table_has_rls_and_the_restrictive_deny_policy(db: AsyncSession) -> None:
    rows = await db.execute(
        text(
            """
            SELECT c.relname, c.relrowsecurity,
                   EXISTS (SELECT 1 FROM pg_policies p
                           WHERE p.schemaname = n.nspname AND p.tablename = c.relname
                             AND p.policyname = :policy AND p.permissive = 'RESTRICTIVE'
                             AND p.cmd = 'ALL' AND p.qual = 'false'
                             AND p.with_check = 'false') AS has_deny
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = :s AND c.relkind = 'r' AND c.relname <> 'alembic_version'
            """
        ),
        {"s": DB_SCHEMA, "policy": DENY_POLICY},
    )
    missing = [name for name, rls, deny in rows if not (rls and deny)]

    assert missing == []
