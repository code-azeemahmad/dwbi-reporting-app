# Database Design

## General rules

- PostgreSQL with SQLAlchemy 2.0 async.
- UUID primary keys where appropriate.
- Foreign keys, uniqueness constraints, check constraints, and indexes must reflect domain invariants.
- Alembic is the only schema migration mechanism.
- Never store image binaries in PostgreSQL.
- Enforce department-level access in service/query logic; consider database-level safeguards only after explicit design review.

## Implemented schema (Alembic revision `c3a9f1d27b60`)

All tables have UUID primary keys. Most have `created_at`, and mutable tables also have `updated_at`. The models live in `backend/app/models/`.

| Table | Fields beyond id/timestamps | Notes |
|---|---|---|
| `users` | full_name, email, hashed_password, is_active | Email is stored lower-cased and is unique |
| `roles` | name, description | Four rows: system_admin, maintenance_officer, chairman, teacher (ADR-014, ADR-024) |
| `user_roles` | user_id, role_id, department_id (null only for system_admin and maintenance_officer) | Unique on (user, role, department), with NULLS NOT DISTINCT. Partial unique index `uq_user_roles_one_chairman_per_department`: one chairman per department. The API keeps a user's roles in one department |
| `refresh_tokens` | user_id, token_hash (SHA-256), family_id, expires_at, revoked_at, replaced_by_id | Rotation and reuse detection |
| `departments` | name, code (upper-case, unique), description, is_active | |
| `buildings` | department_id, name, address, is_active | Unique (department, name) |
| `floors` | building_id, name, floor_number, is_active | Unique (building, floor_number) |
| `rooms` | floor_id, room_number, room_name, is_active | Unique (floor, room_number) |
| `issue_categories` | name (unique), description, is_financial, is_active, template_title, template_description (optional ready-made report text) | Global, not per-department (ADR-007) |
| `issues` | issue_number (unique), department_id, building_id, floor_id, room_id, category_id, created_by, title, description, priority, status, estimated_cost, requested_budget, justification, duplicate_of_id, resolved_at, closed_at | Status and priority are constrained by check constraints. The location hierarchy is validated in the service |
| `issue_counters` | department_id, year, last_value | Gap-tolerant per-department yearly sequence used for `CODE-YYYY-NNNNN` numbers |
| `uploads` | owner_id, object_key (unique), original_filename, content_type, file_size, expires_at, attached_at, issue_id | Staged uploads (ADR-P001) |
| `issue_images` | issue_id, uploaded_by, object_key (unique), original_filename, content_type, file_size | Photos and short videos (see `content_type`). Metadata only; the bytes live in object storage |
| `issue_comments` | issue_id, user_id, content, visibility (`internal` / `maintenance` / `reporter_visible`) | |
| `issue_status_history` | issue_id, changed_by, old_status (null on creation), new_status, reason | Append-only, written for every transition. |
| `issue_assignments` | issue_id, officer_id, assigned_by, instructions, worker_count (null until work starts), assigned_at, started_at, ended_at | Who has the issue for repair. A partial unique index allows one row without `ended_at` per issue (ADR-024) |
| `issue_changes` | issue_id, changed_by, field (`priority` / `category` / `officer` / `workers`), old_value, new_value | Append-only. Values are the text at the time, so renaming a category does not rewrite history (ADR-020) |
| `rate_limit_hits` | key_hash, expires_at | Counted attempts. The hash hides the email or IP address; expired rows are deleted (ADR-020) |
| `notifications` | recipient_id, issue_id, title, message, is_read | |

## Required indexes from brief

Implemented: indexes on department_id, created_by, category_id, status, priority, created_at and room_id on `issues`, a composite `(department_id, status, created_at)` index for department-scoped lists, and foreign-key indexes on the child tables.

## Constraints and design checks

- Email uniqueness and normalized comparison policy.
- Department/building/floor/room hierarchy consistency.
- Issue location must be consistent: room belongs to floor, floor belongs to building, building belongs to issue department.
- Room may be null for permitted department-level financial issues.
- Category must be active when selected for a new issue, subject to policy.
- Priority and status must be constrained to supported values.
- Comment visibility must be one of `internal`, `maintenance` or `reporter_visible`.
- Status history should be append-only from application behavior.
- Object keys must be unique and server-generated.

## Schema questions: status

Resolved provisionally (see `docs/architecture/decisions.md`; still awaiting user approval):
- Financial fields live on `issues`. Supporting documents are **not implemented**.
- Staged uploads use the `uploads` table. Refresh tokens use `refresh_tokens`.
- Categories are global. A user belongs to one department.
- Issue numbers are `<DEPT_CODE>-<YEAR>-<5-digit sequence>`, unique globally.
