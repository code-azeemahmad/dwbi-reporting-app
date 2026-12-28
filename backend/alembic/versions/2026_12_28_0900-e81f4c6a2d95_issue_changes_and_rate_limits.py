"""issue changes and rate limits

- issue_changes: who changed an issue's priority or category, and from what to what.
- rate_limit_hits: counted attempts, shared by all backend processes. Holds only a hash
  of the subject, never an email or IP address.

Same isolation as every other table (see 5b1d0c7e2a91): RLS enabled with the
restrictive deny-all policy for client roles.

Revision ID: e81f4c6a2d95
Revises: c3a9f1d27b60
Create Date: 2026-12-28 09:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


SCHEMA = "dwbi_project"  # frozen literal: migrations must not depend on app code
DENY_POLICY = "deny_all_client_roles"
TABLES = ("issue_changes", "rate_limit_hits")

# revision identifiers, used by Alembic.
revision: str = "e81f4c6a2d95"
down_revision: Union[str, Sequence[str], None] = "c3a9f1d27b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _create_issue_changes() -> None:
    op.create_table(
        "issue_changes",
        sa.Column("issue_id", sa.Uuid(), nullable=False),
        sa.Column("changed_by", sa.Uuid(), nullable=False),
        sa.Column("field", sa.String(length=20), nullable=False),
        sa.Column("old_value", sa.String(length=100), nullable=False),
        sa.Column("new_value", sa.String(length=100), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "field IN ('priority', 'category')", name=op.f("ck_issue_changes_field_valid")
        ),
        sa.ForeignKeyConstraint(
            ["issue_id"],
            [f"{SCHEMA}.issues.id"],
            name=op.f("fk_issue_changes_issue_id_issues"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by"],
            [f"{SCHEMA}.users.id"],
            name=op.f("fk_issue_changes_changed_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_issue_changes")),
        schema=SCHEMA,
    )
    for column in ("issue_id", "changed_by"):
        op.create_index(
            op.f(f"ix_issue_changes_{column}"), "issue_changes", [column], schema=SCHEMA
        )


def _create_rate_limit_hits() -> None:
    op.create_table(
        "rate_limit_hits",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rate_limit_hits")),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_rate_limit_hits_key_expires",
        "rate_limit_hits",
        ["key_hash", "expires_at"],
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_rate_limit_hits_expires_at"), "rate_limit_hits", ["expires_at"], schema=SCHEMA
    )


def _isolate(table: str) -> None:
    op.execute(f"ALTER TABLE {SCHEMA}.{table} ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {DENY_POLICY} ON {SCHEMA}.{table} AS RESTRICTIVE FOR ALL "
        "TO PUBLIC USING (false) WITH CHECK (false)"
    )
    # Explicit grants (shared-instance rule); skipped where the Supabase roles don't exist.
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
               AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated')
               AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
                REVOKE ALL ON {SCHEMA}.{table} FROM anon, authenticated;
                GRANT ALL ON {SCHEMA}.{table} TO service_role;
            END IF;
        END
        $$;
        """
    )


def upgrade() -> None:
    """Upgrade schema."""
    _create_issue_changes()
    _create_rate_limit_hits()
    for table in TABLES:
        _isolate(table)


def downgrade() -> None:
    """Downgrade schema."""
    for table in reversed(TABLES):
        op.drop_table(table, schema=SCHEMA)  # its policy and indexes go with it
