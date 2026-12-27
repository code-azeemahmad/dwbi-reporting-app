"""three roles: admin, teacher, chairman (ADR-014)

Removes the convenience officer and maintenance staff roles and the assignment step,
and allows one chairman per department.

- Issues waiting in `assigned` go back to `approved`, with a history entry in the name
  of whoever assigned them.
- Accounts left without any role are deactivated, not deleted: the history names them.
- `issue_assignments` is dropped and its rows are lost. The status history keeps its
  old `assigned` entries, so that constraint still accepts the value.

The downgrade restores the structure and the two roles, not the deleted grants or rows.

Revision ID: c3a9f1d27b60
Revises: bc4dde78a96d
Create Date: 2026-12-27 09:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

SCHEMA = "dwbi_project"  # frozen literal: migrations must not depend on app code
DENY_POLICY = "deny_all_client_roles"
CHAIRMAN_ROLE_ID = 3  # inserted third by revision 27750c254355
ONE_CHAIRMAN_INDEX = "uq_user_roles_one_chairman_per_department"

OLD_STATUSES = (
    "'submitted', 'under_review', 'approved', 'assigned', 'in_progress', "
    "'resolved', 'closed', 'rejected', 'duplicate'"
)
NEW_STATUSES = (
    "'submitted', 'under_review', 'approved', 'in_progress', "
    "'resolved', 'closed', 'rejected', 'duplicate'"
)
REMOVED_ROLES = "'convenience_officer', 'maintenance_staff'"

revision: str = "c3a9f1d27b60"
down_revision: Union[str, Sequence[str], None] = "bc4dde78a96d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _check_preconditions() -> None:
    conn = op.get_bind()
    # Nobody may assign an issue or grant a role between the checks and the changes.
    conn.execute(sa.text(f"LOCK TABLE {SCHEMA}.issues, {SCHEMA}.user_roles IN EXCLUSIVE MODE"))
    role_id = conn.scalar(sa.text(f"SELECT id FROM {SCHEMA}.roles WHERE name = 'chairman'"))
    if role_id != CHAIRMAN_ROLE_ID:
        raise RuntimeError(
            f"roles.id of the chairman is {role_id}, expected {CHAIRMAN_ROLE_ID}; "
            "nothing was changed"
        )
    crowded = conn.scalars(
        sa.text(
            f"""
            SELECT d.code FROM {SCHEMA}.user_roles ur
            JOIN {SCHEMA}.departments d ON d.id = ur.department_id
            WHERE ur.role_id = {CHAIRMAN_ROLE_ID}
            GROUP BY d.code HAVING count(*) > 1 ORDER BY d.code
            """
        )
    ).all()
    if crowded:
        raise RuntimeError(
            f"more than one chairman in: {', '.join(crowded)}. Leave one per department "
            "and run the migration again; nothing was changed"
        )


def _replace_check(table: str, name: str, condition: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, schema=SCHEMA, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, condition, schema=SCHEMA)


def upgrade() -> None:
    _check_preconditions()

    op.execute(
        f"""
        INSERT INTO {SCHEMA}.issue_status_history
            (id, issue_id, changed_by, old_status, new_status, reason)
        SELECT gen_random_uuid(), i.id, coalesce(a.assigned_by, i.created_by),
               'assigned', 'approved', 'Assignment step removed'
        FROM {SCHEMA}.issues i
        LEFT JOIN LATERAL (
            SELECT assigned_by FROM {SCHEMA}.issue_assignments
            WHERE issue_id = i.id ORDER BY assigned_at DESC LIMIT 1
        ) a ON true
        WHERE i.status = 'assigned'
        """
    )
    op.execute(f"UPDATE {SCHEMA}.issues SET status = 'approved' WHERE status = 'assigned'")
    _replace_check("issues", "status_valid", f"status IN ({NEW_STATUSES})")
    op.drop_table("issue_assignments", schema=SCHEMA)

    op.execute(
        f"""
        WITH removed AS (
            DELETE FROM {SCHEMA}.user_roles ur USING {SCHEMA}.roles r
            WHERE r.id = ur.role_id AND r.name IN ({REMOVED_ROLES})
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
    op.execute(f"DELETE FROM {SCHEMA}.roles WHERE name IN ({REMOVED_ROLES})")
    _replace_check("roles", "name_valid", "name IN ('teacher', 'chairman', 'system_admin')")
    op.create_index(
        ONE_CHAIRMAN_INDEX,
        "user_roles",
        ["department_id"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text(f"role_id = {CHAIRMAN_ROLE_ID}"),
    )


def downgrade() -> None:
    op.drop_index(ONE_CHAIRMAN_INDEX, table_name="user_roles", schema=SCHEMA)
    _replace_check(
        "roles",
        "name_valid",
        "name IN ('teacher', 'convenience_officer', 'chairman', 'system_admin', "
        "'maintenance_staff')",
    )
    op.execute(
        f"""
        INSERT INTO {SCHEMA}.roles (id, name, description) VALUES
            (2, 'convenience_officer', 'Reviews, assigns and tracks department issues'),
            (5, 'maintenance_staff', 'Performs assigned maintenance work')
        """
    )
    _replace_check("issues", "status_valid", f"status IN ({OLD_STATUSES})")
    op.create_table(
        "issue_assignments",
        sa.Column("issue_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_to", sa.Uuid(), nullable=False),
        sa.Column("assigned_by", sa.Uuid(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("unassigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["assigned_by"],
            [f"{SCHEMA}.users.id"],
            name=op.f("fk_issue_assignments_assigned_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_to"],
            [f"{SCHEMA}.users.id"],
            name=op.f("fk_issue_assignments_assigned_to_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["issue_id"],
            [f"{SCHEMA}.issues.id"],
            name=op.f("fk_issue_assignments_issue_id_issues"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_issue_assignments")),
        schema=SCHEMA,
    )
    for column in ("assigned_by", "assigned_to", "issue_id"):
        op.create_index(
            op.f(f"ix_issue_assignments_{column}"), "issue_assignments", [column], schema=SCHEMA
        )
    # Grants on new tables follow the schema's default privileges (revision 5b1d0c7e2a91).
    op.execute(f"ALTER TABLE {SCHEMA}.issue_assignments ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {DENY_POLICY} ON {SCHEMA}.issue_assignments AS RESTRICTIVE FOR ALL "
        "TO PUBLIC USING (false) WITH CHECK (false)"
    )
