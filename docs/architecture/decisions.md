# Architecture Decision Records

Record material technical decisions here. Do not rewrite history; add a dated decision with status.

## Accepted decisions from the project brief

### ADR-001: Modular monolith
- Status: Accepted
- Decision: Build one modular application backend rather than microservices.
- Reason: Keep operational and architectural complexity proportionate to the initial system.

### ADR-002: Private S3 object storage
- Status: Accepted
- Decision: Store image objects in a private S3 bucket; store object keys and metadata in PostgreSQL.
- Reason: Keep binary objects out of the relational database and enforce access through authorized, short-lived URLs.

### ADR-003: Async SQLAlchemy and Alembic
- Status: Accepted
- Decision: Use SQLAlchemy 2.0 async ORM and Alembic for schema evolution.
- Reason: Consistent async backend data access and versioned schema changes.

### ADR-004: Backend-enforced RBAC and department isolation
- Status: Accepted
- Decision: Every protected backend operation enforces role and department scope.
- Reason: Frontend route protection cannot prevent direct API access or IDOR.

## Decisions pending

### ADR-P001: New-report image upload staging
- Status: Proposed / needs approval
- Question: How does the system authorize presigned uploads before a final issue ID exists?
- Options to evaluate: draft issue record; upload session with server-generated UUID; temporary staging prefix with ownership metadata.
- Required properties: user ownership, expiration, completion verification, cleanup, no cross-user attachment.

### ADR-P002: Refresh-token persistence
- Status: Proposed / needs approval
- Question: Where are refresh tokens or token identifiers stored, rotated, and revoked?
- Required properties: rotation, reuse detection strategy, logout/revocation, secure browser storage.

### ADR-P003: Maintenance staff identity model
- Status: Proposed / needs approval
- Question: Is maintenance staff a fifth role, an external assignee record, or a user type with scoped access?
- Impact: assignment, status updates, login, dashboard, and notification permissions.

### ADR-P004: Financial approval policy
- Status: Proposed / needs approval
- Question: Which role approves financial requests and what thresholds/evidence are required?

### ADR-P005: Notification reliability
- Status: Proposed / needs approval
- Question: Should notifications be created in the same transaction or through an outbox/background worker?

## Provisional decisions (implemented 2026-12-07, awaiting owner review)

The project owner authorized autonomous implementation of all phases and asked that items requiring approval be left for review. The following pending decisions blocked implementation, so a conservative default was implemented and is marked **Provisional**. Each is isolated so it can be changed without redesign.

### ADR-005: Local object storage instead of AWS S3 (owner instruction)
- Status: Accepted (owner instruction, 2026-12-07)
- Decision: Images are stored through an `ObjectStorage` interface (`backend/app/services/storage.py`) with a local-filesystem implementation (`LOCAL_STORAGE_ROOT`). Reads go through short-lived HMAC-signed URLs served by the API, mirroring S3 presigned GET semantics. An S3 implementation can replace the local one later without API changes.
- Consequences: No AWS access is used. Production S3/IAM work remains pending approval.
- Update (ADR-008): a Supabase Storage implementation now exists alongside the local one; `STORAGE_BACKEND` selects it.

### ADR-008: Supabase PostgreSQL and Storage in a shared instance (owner instruction)
- Status: Accepted (owner instruction, 2026-12-07)
- Context: The database moves from the local PostgreSQL container to a Supabase project shared with other applications. The owner's rules for that instance: every object in the `dwbi_project` schema, RLS with explicit policies on every table, buckets prefixed `dwbi_project-`.
- Decision:
  - All tables, indexes, constraints and the `alembic_version` table live in `dwbi_project` (`DB_SCHEMA` in `backend/app/db/base.py`). Migrations qualify every object with the schema, and nothing is created in `public`.
  - Access is backend-only (owner choice). The FastAPI backend connects as the table owner through the Supavisor session pooler and keeps enforcing RBAC and department isolation itself (ADR-004). Every table has RLS enabled and a RESTRICTIVE `deny_all_client_roles` policy (`USING (false) WITH CHECK (false)`). `anon` and `authenticated` get no grants, and `service_role` keeps full access for operators. So the Data API can never expose rows, including password hashes, even if the schema is exposed by mistake.
  - Authentication stays in FastAPI (owner choice): its own `users` table, Argon2 and JWT cookies. Supabase Auth and `auth.users` are not used, so no `profiles` table is needed.
  - Images go to the private bucket `dwbi_project-images` through the Storage REST API (`SupabaseObjectStorage`), using the server-only secret key. The browser receives only short-lived Supabase signed URLs, issued after the API authorises access. Signing is batched (one request per image list).
  - Tests always use the local PostgreSQL container. The suite refuses to run against a Supabase host because it drops schemas and truncates tables.
  - Data: fresh schema plus seed. Local data is not copied (owner choice).
- Consequences: Every future migration that adds a table must enable RLS and add the same deny policy. `tests/test_schema_isolation.py` fails otherwise. The direct connection (`db.<ref>.supabase.co`) is IPv6-only, so the session pooler (port 5432, `?ssl=require`) is used. The transaction pooler (port 6543) is not supported, because asyncpg prepared statements need session mode.

### ADR-P001 → Provisional: Upload staging via owned pending uploads
- Decision: The browser uploads each image to `POST /api/v1/uploads` (multipart). The API validates type by file signature (JPEG/PNG/WebP), size and the per-user pending limit, stores the object under a server-generated key, and records an `uploads` row owned by the user with an expiry. `POST /issues` accepts `upload_ids`; the service verifies each is owned by the caller, unexpired and unattached, then converts them to `issue_images` in the same transaction as the issue. Adding images to an existing issue uses the same flow. Expired unattached uploads are deleted by `python -m app.cli cleanup-uploads`.
- Satisfies: ownership, expiry, verification before submission, cleanup, no cross-user attachment.

### ADR-P002 → Provisional: Refresh tokens
- Decision: A short-lived JWT access token (15 min) and an opaque refresh token (7 days), both in HttpOnly, SameSite=Lax cookies (Secure in production). Refresh tokens are stored as SHA-256 hashes in `refresh_tokens` with a `family_id`. Each refresh rotates the token; reusing a rotated token revokes the whole family. Logout revokes the presented token. State-changing requests must carry an allowed `Origin` (CSRF defence in addition to SameSite).

### ADR-P003 → Provisional: Maintenance staff is a fifth, department-scoped role
- Decision: Role `maintenance_staff`. Maintenance staff can sign in, see only issues currently assigned to them (a reassigned staff member loses access, including to internal comments), comment on them (internal visibility), and move them Assigned → In Progress → Resolved.

### ADR-P004 → Provisional: Financial approval
- Decision: Issues in a category flagged `is_financial`, and issues with priority `critical`, can be approved (Under Review → Approved) only by the Chairman. Other issues can be approved by the Convenience Officer or the Chairman. No monetary thresholds are implemented.
- Guard (security review, 2026-12-07): once an issue requires chairman approval, only the Chairman may lower its priority from `critical` or move it to a non-financial category. Otherwise an officer could downgrade the issue and approve it alone (error code `chairman_approval_required`).

### ADR-P005 → Provisional: Notifications in the same transaction
- Decision: Notification rows are written in the same database transaction as the triggering change. No outbox or worker. Email remains deferred.

### ADR-006 → Provisional: Status transition matrix
| From | To | Allowed roles | Reason required |
|---|---|---|---|
| submitted | under_review | officer, chairman | no |
| submitted, under_review | rejected | officer, chairman | yes |
| submitted, under_review | duplicate | officer, chairman | yes (+ optional `duplicate_of_id`) |
| under_review | approved | officer (non-financial, non-critical), chairman | no |
| approved | assigned | officer, chairman (only via the assignment endpoint) | no |
| assigned | in_progress | assigned maintenance staff, officer, chairman | no |
| in_progress | resolved | assigned maintenance staff, officer, chairman | no |
| resolved | closed | officer, chairman | no |
- Reopening and transitions out of closed/rejected/duplicate are **not** supported until approved.
- System administrators manage configuration and have read-only system-wide issue visibility; they do not drive the workflow.

### ADR-007 → Provisional: Other open product details
- Issue number: `{DEPARTMENT_CODE}-{YEAR}-{NNNNN}`, sequential per department and year (row-locked counter table).
- Categories are global (not per department).
- A user may hold roles in several departments (`user_roles.department_id`); the system administrator role has a null department (system-wide).
- Duplicate detection is manual (officer/chairman marks it and may reference the original issue).
- "Delayed" means an issue not in resolved/closed/rejected/duplicate that is older than `DELAY_THRESHOLD_DAYS` (default 7).
- Financial issue fields: `estimated_cost`, `requested_budget`, `justification`. Supporting **documents** (non-image files) are not implemented, pending a decision on allowed formats.
- Teachers see only reporter-visible comments and can post only reporter-visible comments.
