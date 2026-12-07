"""row level security and grants for the dwbi_project schema

Only the FastAPI backend reads or writes this schema. It connects as the role that
owns the tables, which is exempt from RLS, and it enforces RBAC and department
isolation itself (ADR-004). Supabase's client roles (`anon`, `authenticated`), which
the public Data API uses, get no privileges and an explicit deny-all policy, so the
users table and its password hashes can never be read through the Data API even if
the schema is exposed by mistake. `service_role` keeps full access for operators.

The role-specific statements are skipped on a plain PostgreSQL server (local Docker,
tests) where the Supabase roles do not exist; RLS is still enabled everywhere.

Revision ID: 5b1d0c7e2a91
Revises: 27750c254355
Create Date: 2026-12-07 16:00:00
"""
from typing import Sequence, Union

from alembic import op

SCHEMA = "dwbi_project"  # frozen literal: migrations must not depend on app code
DENY_POLICY = "deny_all_client_roles"

# Every table created by earlier revisions. A later migration that adds a table must
# enable RLS and create the same policy for it.
TABLES = (
    "departments",
    "issue_categories",
    "roles",
    "users",
    "buildings",
    "issue_counters",
    "refresh_tokens",
    "user_roles",
    "floors",
    "rooms",
    "issues",
    "issue_assignments",
    "issue_comments",
    "issue_images",
    "issue_status_history",
    "notifications",
    "uploads",
)

revision: str = "5b1d0c7e2a91"
down_revision: Union[str, Sequence[str], None] = "27750c254355"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _if_roles_exist(statements: str) -> str:
    """Wrap SQL so it runs only on a Supabase server (where its roles exist)."""
    return f"""
    DO $$
    BEGIN
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
           AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated')
           AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
            {statements}
        END IF;
    END
    $$;
    """


def upgrade() -> None:
    for table in TABLES:
        qualified = f"{SCHEMA}.{table}"
        op.execute(f"ALTER TABLE {qualified} ENABLE ROW LEVEL SECURITY")
        # RESTRICTIVE + USING (false): no permissive policy can ever open a row to
        # PUBLIC. The table owner (the backend) and BYPASSRLS roles are unaffected.
        op.execute(
            f"CREATE POLICY {DENY_POLICY} ON {qualified} AS RESTRICTIVE FOR ALL "
            "TO PUBLIC USING (false) WITH CHECK (false)"
        )

    op.execute(
        _if_roles_exist(
            f"""
            REVOKE ALL ON SCHEMA {SCHEMA} FROM anon, authenticated;
            REVOKE ALL ON ALL TABLES IN SCHEMA {SCHEMA} FROM anon, authenticated;
            REVOKE ALL ON ALL SEQUENCES IN SCHEMA {SCHEMA} FROM anon, authenticated;
            REVOKE ALL ON ALL FUNCTIONS IN SCHEMA {SCHEMA} FROM anon, authenticated;
            ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA}
                REVOKE ALL ON TABLES FROM anon, authenticated;
            ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA}
                REVOKE ALL ON SEQUENCES FROM anon, authenticated;
            ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA}
                REVOKE ALL ON FUNCTIONS FROM anon, authenticated;
            GRANT USAGE ON SCHEMA {SCHEMA} TO service_role;
            GRANT ALL ON ALL TABLES IN SCHEMA {SCHEMA} TO service_role;
            GRANT ALL ON ALL SEQUENCES IN SCHEMA {SCHEMA} TO service_role;
            ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA}
                GRANT ALL ON TABLES TO service_role;
            ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA}
                GRANT ALL ON SEQUENCES TO service_role;
            """
        )
    )


def downgrade() -> None:
    op.execute(
        _if_roles_exist(
            f"""
            ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA}
                REVOKE ALL ON TABLES FROM service_role;
            ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA}
                REVOKE ALL ON SEQUENCES FROM service_role;
            REVOKE ALL ON ALL TABLES IN SCHEMA {SCHEMA} FROM service_role;
            REVOKE ALL ON ALL SEQUENCES IN SCHEMA {SCHEMA} FROM service_role;
            REVOKE USAGE ON SCHEMA {SCHEMA} FROM service_role;
            """
        )
    )
    for table in TABLES:
        qualified = f"{SCHEMA}.{table}"
        op.execute(f"DROP POLICY IF EXISTS {DENY_POLICY} ON {qualified}")
        op.execute(f"ALTER TABLE {qualified} DISABLE ROW LEVEL SECURITY")
