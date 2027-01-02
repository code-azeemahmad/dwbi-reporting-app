"""maintenance officer (ADR-024)

- Role `maintenance_officer`, which belongs to no department.
- issue_assignments: which officer has an issue, with how many workers. At most one
  active row per issue. (A table of this name existed until c3a9f1d27b60; it had other
  columns and was dropped there.)
- `assigned` is an issue status again, and `maintenance` a comment visibility.
- issue_changes also keeps changes of officer and workers.

The downgrade moves waiting issues back to `approved`, turns maintenance comments into
private notes, and deactivates accounts left without a role. Assignments are lost.

Revision ID: f2b7c5d81e34
Revises: e81f4c6a2d95
Create Date: 2027-01-02 09:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


SCHEMA = "dwbi_project"  # frozen literal: migrations must not depend on app code
DENY_POLICY = "deny_all_client_roles"
TABLE = "issue_assignments"
ROLE = "maintenance_officer"

OLD_STATUSES = (
    "'submitted', 'under_review', 'approved', 'in_progress', "
    "'resolved', 'closed', 'rejected', 'duplicate'"
)
NEW_STATUSES = (
    "'submitted', 'under_review', 'approved', 'assigned', 'in_progress', "
    "'resolved', 'closed', 'rejected', 'duplicate'"
)

# revision identifiers, used by Alembic.
revision: str = "f2b7c5d81e34"
down_revision: Union[str, Sequence[str], None] = "e81f4c6a2d95"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _replace_check(table: str, name: str, condition: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, schema=SCHEMA, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, condition, schema=SCHEMA)


def _create_assignments() -> None:
    op.create_table(
        TABLE,
        sa.Column("issue_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_by", sa.Uuid(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("worker_count", sa.Integer(), nullable=True),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "worker_count IS NULL OR worker_count > 0",
            name=op.f("ck_issue_assignments_worker_count_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["issue_id"],
            [f"{SCHEMA}.issues.id"],
            name=op.f("fk_issue_assignments_issue_id_issues"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["officer_id"],
            [f"{SCHEMA}.users.id"],
            name=op.f("fk_issue_assignments_officer_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by"],
            [f"{SCHEMA}.users.id"],
            name=op.f("fk_issue_assignments_assigned_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_issue_assignments")),
        schema=SCHEMA,
    )
    for column in ("issue_id", "officer_id", "assigned_by"):
        op.create_index(op.f(f"ix_issue_assignments_{column}"), TABLE, [column], schema=SCHEMA)
    op.create_index(
        "uq_issue_assignments_one_active_per_issue",
        TABLE,
        ["issue_id"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("ended_at IS NULL"),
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
    _replace_check(
        "roles",
        "name_valid",
        f"name IN ('teacher', 'chairman', 'system_admin', '{ROLE}')",
    )
    op.execute(
        f"INSERT INTO {SCHEMA}.roles (name, description) VALUES "
        f"('{ROLE}', 'Central maintenance office: repairs the issues chairmen send')"
    )
    _replace_check("issues", "status_valid", f"status IN ({NEW_STATUSES})")
    _replace_check(
        "issue_comments",
        "visibility_valid",
        "visibility IN ('internal', 'reporter_visible', 'maintenance')",
    )
    _replace_check(
        "issue_changes", "field_valid", "field IN ('priority', 'category', 'officer', 'workers')"
    )
    _create_assignments()
    _isolate(TABLE)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        f"""
        INSERT INTO {SCHEMA}.issue_status_history
            (id, issue_id, changed_by, old_status, new_status, reason)
        SELECT gen_random_uuid(), i.id, coalesce(a.assigned_by, i.created_by),
               'assigned', 'approved', 'Maintenance officer role removed'
        FROM {SCHEMA}.issues i
        LEFT JOIN {SCHEMA}.{TABLE} a ON a.issue_id = i.id AND a.ended_at IS NULL
        WHERE i.status = 'assigned'
        """
    )
    op.execute(f"UPDATE {SCHEMA}.issues SET status = 'approved' WHERE status = 'assigned'")
    op.drop_table(TABLE, schema=SCHEMA)  # its policy and indexes go with it
    op.execute(f"DELETE FROM {SCHEMA}.issue_changes WHERE field IN ('officer', 'workers')")
    _replace_check("issue_changes", "field_valid", "field IN ('priority', 'category')")
    # Never to the reporter: these were not written for them.
    op.execute(
        f"UPDATE {SCHEMA}.issue_comments SET visibility = 'internal' "
        "WHERE visibility = 'maintenance'"
    )
    _replace_check(
        "issue_comments", "visibility_valid", "visibility IN ('internal', 'reporter_visible')"
    )
    _replace_check("issues", "status_valid", f"status IN ({OLD_STATUSES})")
    op.execute(
        f"""
        WITH removed AS (
            DELETE FROM {SCHEMA}.user_roles ur USING {SCHEMA}.roles r
            WHERE r.id = ur.role_id AND r.name = '{ROLE}'
            RETURNING ur.id, ur.user_id
        )
        UPDATE {SCHEMA}.users u SET is_active = false, updated_at = now()
        WHERE u.id IN (SELECT user_id FROM removed)
          AND NOT EXISTS (
              SELECT 1 FROM {SCHEMA}.user_roles kept
              WHERE kept.user_id = u.id AND kept.id NOT IN (SELECT id FROM removed)
          )
        """
    )
    op.execute(f"DELETE FROM {SCHEMA}.roles WHERE name = '{ROLE}'")
    _replace_check("roles", "name_valid", "name IN ('teacher', 'chairman', 'system_admin')")
