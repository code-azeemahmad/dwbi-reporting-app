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

## Decisions that were pending (all resolved)

### ADR-P001: New-report image upload staging
- Status: Resolved. Accepted as implemented; see the "→ Accepted" entry below
- Question: How does the system authorize presigned uploads before a final issue ID exists?
- Options to evaluate: draft issue record; upload session with server-generated UUID; temporary staging prefix with ownership metadata.
- Required properties: user ownership, expiration, completion verification, cleanup, no cross-user attachment.

### ADR-P002: Refresh-token persistence
- Status: Resolved. Accepted as implemented; see the "→ Accepted" entry below
- Question: Where are refresh tokens or token identifiers stored, rotated, and revoked?
- Required properties: rotation, reuse detection strategy, logout/revocation, secure browser storage.

### ADR-P003: Maintenance staff identity model
- Status: Resolved. Accepted as implemented; see the "→ Accepted" entry below
- Question: Is maintenance staff a fifth role, an external assignee record, or a user type with scoped access?
- Impact: assignment, status updates, login, dashboard, and notification permissions.

### ADR-P004: Financial approval policy
- Status: Resolved. Accepted as implemented; see the "→ Accepted" entry below
- Question: Which role approves financial requests and what thresholds/evidence are required?

### ADR-P005: Notification reliability
- Status: Resolved. Accepted as implemented; see the "→ Accepted" entry below
- Question: Should notifications be created in the same transaction or through an outbox/background worker?

## Decisions implemented 2026-12-07 (accepted by the owner on 2026-12-08)

The project owner authorized autonomous implementation of all phases and asked that items requiring approval be left for review. The following pending decisions blocked implementation, so a conservative default was implemented and marked Provisional. The owner accepted all of them on 2026-12-08. Each stays isolated so it can be changed without redesign.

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

### ADR-P001 → Accepted: Upload staging via owned pending uploads
- Status: Accepted (owner, 2026-12-08)
- Decision: The browser uploads each image to `POST /api/v1/uploads` (multipart). The API validates type by file signature (JPEG/PNG/WebP), size and the per-user pending limit, stores the object under a server-generated key, and records an `uploads` row owned by the user with an expiry. `POST /issues` accepts `upload_ids`; the service verifies each is owned by the caller, unexpired and unattached, then converts them to `issue_images` in the same transaction as the issue. Adding images to an existing issue uses the same flow. Expired unattached uploads are deleted by `python -m app.cli cleanup-uploads`.
- Satisfies: ownership, expiry, verification before submission, cleanup, no cross-user attachment.

### ADR-P002 → Accepted: Refresh tokens
- Status: Accepted (owner, 2026-12-08)
- Decision: A short-lived JWT access token (15 min) and an opaque refresh token (7 days), both in HttpOnly, SameSite=Lax cookies (Secure in production). Refresh tokens are stored as SHA-256 hashes in `refresh_tokens` with a `family_id`. Each refresh rotates the token; reusing a rotated token revokes the whole family (after a 10-second allowance for a second tab, ADR-020). Logout revokes the presented token. State-changing requests must carry an allowed `Origin` (CSRF defence in addition to SameSite).

### ADR-P003 → Accepted: Maintenance staff is a fifth, department-scoped role
- Status: Superseded by ADR-014 (2026-12-27)
- Decision: Role `maintenance_staff`. Maintenance staff can sign in, see only issues currently assigned to them (a reassigned staff member loses access, including to internal comments), comment on them (internal visibility), and move them Assigned → In Progress → Resolved.

### ADR-P004 → Accepted: Financial approval
- Status: Superseded by ADR-014 (2026-12-27)
- Decision: Issues in a category flagged `is_financial`, and issues with priority `critical`, can be approved (Under Review → Approved) only by the Chairman. Other issues can be approved by the Convenience Officer or the Chairman. No monetary thresholds are implemented.
- Guard (security review, 2026-12-07): once an issue requires chairman approval, only the Chairman may lower its priority from `critical` or move it to a non-financial category. Otherwise an officer could downgrade the issue and approve it alone (error code `chairman_approval_required`).

### ADR-P005 → Accepted: Notifications in the same transaction
- Status: Accepted (owner, 2026-12-08)
- Decision: Notification rows are written in the same database transaction as the triggering change. No outbox or worker. Email is sent after commit (ADR-011).

### ADR-006 → Accepted: Status transition matrix
- Status: Superseded by ADR-014 (2026-12-27)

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
| resolved, closed | under_review (reopen) | reporter, officer, chairman | yes |
- Rejected and duplicate are final. Reopening is described in ADR-009.
- System administrators manage configuration and have read-only system-wide issue visibility; they do not drive the workflow.

### ADR-007 → Accepted: Other open product details
- Status: Accepted (owner, 2026-12-08); roles in several departments superseded by ADR-015
- Issue number: `{DEPARTMENT_CODE}-{YEAR}-{NNNNN}`, sequential per department and year (row-locked counter table).
- Categories are global (not per department).
- A user may hold roles in several departments (`user_roles.department_id`); the system administrator role has a null department (system-wide).
- Duplicate detection is manual (officer/chairman marks it and may reference the original issue).
- "Delayed" means an issue not in resolved/closed/rejected/duplicate that is older than `DELAY_THRESHOLD_DAYS` (default 7).
- Financial issue fields: `estimated_cost`, `requested_budget`, `justification`. Supporting documents: PDF only (ADR-010).
- Teachers see only reporter-visible comments and can post only reporter-visible comments.

## Decisions from the owner, 2026-12-08

### ADR-009: Reopening resolved or closed issues
- Status: Accepted (owner, 2026-12-08)
- Decision: The reporter, the convenience officer or the chairman can move a resolved or closed issue back to `under_review`. A reason is required and recorded in the status history. Rejected and duplicate issues stay final.
- On reopen, `resolved_at` and `closed_at` are cleared and the current assignment is ended (`unassigned_at`), so the issue is approved and assigned again; the previous assignee loses access until reassigned. The department's officers and chairman are notified.

### ADR-010: Supporting documents for financial requests
- Status: Accepted (owner, 2026-12-08)
- Decision: PDF only, at most 10 MB each (`UPLOAD_MAX_BYTES`), counted in the limit of 3 files per issue (ADR-020; it was 5 documents), only on issues in a financial category. Checked by file signature (`%PDF-`) and declared type. Stored under a server-generated `documents/...` key in the same private bucket (`application/pdf` added to its allowed types), metadata in `issue_documents` (RLS deny policy like every table).
- Uploaded directly to an existing issue (`POST /issues/{id}/documents`), not staged. The reporter can add documents while the issue is submitted or under review, managers until it is resolved. Removal follows the image rule. Links are short-lived and download as attachments (`Content-Disposition: attachment`), never rendered inline on the API origin.

### ADR-011: Email for key events over SMTP
- Status: Accepted (owner, 2026-12-08)
- Decision: Generic SMTP (stdlib `smtplib` in a worker thread; no new dependency), configured by `SMTP_*` settings and off while `SMTP_HOST` is empty. Emails: status changes to the reporter, assignment to the staff member, approval requests to the chairman. Never to the acting user or deactivated users.
- Messages are queued on the database session during the request and handed to a background task only after a successful commit (SQLAlchemy `after_commit`); a rollback discards them. Delivery failures are logged by error type only and never fail the request. No retry queue: a lost email is acceptable because the in-app notification is the record.

### ADR-012: Teacher self sign-up with email codes, password reset, and session management
- Status: Accepted (owner, 2026-12-08: domains per department, teacher picks the department, active on verification; forgot/change password, sessions page, idle timeout)
- Sign-up: each department lists accepted email domains (`departments.email_domains`, edited by admins; empty = closed, the default). A teacher enters name, university email, password and picks one of the active departments accepting that exact domain. The details go to `pending_signups` and a 6-digit code is emailed; the `users` row with the Teacher role in that department is created only when the code is verified, and the teacher is signed in. Other roles are still created by administrators.
- Codes: random 6 digits, stored as HMAC-SHA256 keyed with the JWT secret, valid `OTP_TTL_MINUTES` (10), at most `OTP_MAX_ATTEMPTS` (5) wrong guesses, one resend per `OTP_RESEND_COOLDOWN_SECONDS` (60); a new code replaces the old. Requests and checks are also limited per client IP (`OTP_REQUEST_RATE_LIMIT` 30, `OTP_VERIFY_RATE_LIMIT` 60 per 15 minutes; generous for shared campus networks) and per recipient address (`OTP_EMAIL_RATE_LIMIT` 5 code or warning emails per 15 minutes).
- No account enumeration: signing up with a registered address answers exactly like a new one and emails the owner a warning instead of a code; forgot-password answers the same for unknown, deactivated and cooled-down addresses; wrong, expired and unknown codes give one error.
- Without SMTP, codes cannot be delivered: outside local/test the endpoints answer 503 `email_unavailable`; in local/test the code is written to the backend log for development.
- Password reset (forgot password) uses a code in `password_reset_codes` and signs out every session. Password change requires the current password (wrong one: 422, the session survives), signs out every other session and is throttled. Both email the owner.
- Sessions: a session is a refresh-token family carrying start time, last use, user agent and IP. Access tokens carry the session id (`sid`); a request is authenticated only while that session is live, so sign-out, "sign out other devices", password changes and deactivation take effect immediately. Expiry is the earlier of `SESSION_IDLE_TIMEOUT_HOURS` (72) after last use and `REFRESH_TOKEN_TTL_DAYS` (7) after sign-in (now an absolute lifetime, no longer extended by refreshes). Users list and sign out their own sessions on the Account page.
- Migration `40818e95599b` (RLS deny policy and explicit grants on both new tables).


### ADR-013: Request latency against a remote database
- Status: Accepted (owner request "the response time should be optimum and should be minimal", 2026-12-08)
- Context: locally, the backend talks to Supabase in `ap-northeast-1` (Tokyo). Measured from the development machine: about 0.2 s per database round-trip and 6 s to open a new connection. Requests took 1.5–2.8 s because each made about seven round-trips.
- Decisions:
  - The sign-in check on every request (user, live session, grants) is one query (`auth_service.load_principal`); a test caps an authenticated list request at 2 statements.
  - No ping on every pool checkout (`pool_pre_ping` off). A connection idle for more than `DB_PING_AFTER_IDLE_SECONDS` (30) is pinged at checkout, and replaced if the server dropped it.
  - The pool hands out the most recently used connection first (`pool_use_lifo`), so prepared statements and type lookups stay cached. It holds `DB_POOL_SIZE` (8) + `DB_MAX_OVERFLOW` (4) connections, within the pooler's client limit for one worker.
  - The pool's connections are opened in the background at start-up (`DB_POOL_WARMUP`), so first page loads do not wait 6 s per connection.
  - The frontend caches organization data for 5 minutes (admin edits invalidate it) and prefetches the next location level, so the building, floor and room dropdowns are filled before they are opened.
- Result (same machine, warm): about 0.6 s per request, down from 1.5–2.8 s; dropdown options in 30–60 ms, down from 0.6–1.9 s.
- Remaining floor: three round-trips per request (transaction start with the sign-in check, the query, transaction end). Only placing the backend near the database removes it: in production, run the backend in the database's region; for fast local development, use the local Postgres in Docker.
- Query time limit: a statement with no reply fails after `DB_COMMAND_TIMEOUT_SECONDS` (30) in the app and 600 s in migrations. Without it, a network drop between the development machine and Supabase left `alembic upgrade head` (and so the backend start-up) waiting forever.
- Follow-up (owner, 2026-12-08): the database moved to a new Supabase project in `ap-south-1` (Mumbai). Schema built with the existing migrations; all `dwbi_project` rows copied and row counts compared. Measured from the development machine: query round-trip 111–213 ms (median 206 ms; the route varies), warm request about 0.44 s inside the backend (was 0.58 s on Tokyo).

## Decisions from the owner, 2026-12-27

### ADR-014: Three roles and a shorter lifecycle
- Status: Accepted (owner, 2026-12-27). Supersedes ADR-P003, ADR-P004 and ADR-006, and the officer and assignment parts of ADR-009 and ADR-011.
- Decision: The only roles are system administrator, teacher and chairman. The convenience officer and maintenance roles, their grants and the assignment feature are removed. The chairman handles every issue of the department.
- Lifecycle: `submitted → under_review → approved → in_progress → resolved → closed`, plus `rejected`, `duplicate` and reopening. The matrix is in `docs/workflows/issue-lifecycle.md`. The chairman can name the electrician or plumber in the optional note when starting work.
- The chairman approves everything, so there is no separate approval rule for financial and critical issues. Instead the chairman is emailed when such an issue is submitted or reopened, or when a report becomes financial or critical (that last case also creates an in-app notification).
- Internal comments are now private notes that the chairman and administrators can read.
- Migration `c3a9f1d27b60`: issues in `assigned` return to `approved` with a history row; `issue_assignments` is dropped; accounts left without a role are deactivated, not deleted. It stops if a department has two chairmen. The downgrade restores the structure, not the deleted rows, so take a backup first.
- Trade-off: one person handles all of a department's issues. If that is too much, add a helper role back.

### ADR-015: University-wide data, one chairman per department
- Status: Accepted (owner, 2026-12-27)
- Decision: The seed holds 15 departments. A teacher or chairman belongs to one department (API validation), and a department has at most one chairman (partial unique index). To hand over, change the old chairman's role, then appoint the new one. The admin dashboard counts active departments without a chairman, because nobody can handle issues there.
- Sign-up accepts only `uet.edu.pk`. `student.uet.edu.pk` was removed because every sign-up becomes a teacher.
- The department list uses a searchable combobox built on `cmdk` (new dependency, MIT), which provides the keyboard and screen-reader behaviour.
- Rooms outside Computer Science and the chairman accounts are placeholders. The demo chairmen share one password and must be replaced before real use.
- Department codes appear in issue numbers (`CIV-2026-00001`), so correct them before issues are reported.

### ADR-016: In-app camera for photos and short videos
- Status: Accepted (owner, 2026-12-27)
- Context: most teachers use phones, and the phone's own camera saves every picture in the gallery.
- Decision: a camera screen built on `getUserMedia`, canvas and `MediaRecorder`; no new dependency. Tap for a photo, hold for a video with sound, 15 seconds at most. Captures stay in memory and use the existing upload flow (ADR-P001) and limits: 10 MB per file and the files-per-issue limit (3 since ADR-020). `<input capture>` is not used, because phones can save those pictures.
- Formats: H.264 in MP4 where the browser can record it, otherwise WebM. Plain `video/mp4` is a last resort, because browsers without H.264 write VP9 into it, which plays without a picture in some players. Older iPhones may not play WebM; there is no server-side conversion.
- Consequences: the camera needs HTTPS or `localhost`. The server checks type and size but not length. Existing Supabase buckets need `init-storage` once to accept videos.

### ADR-017: Data warehouse: lake, lakehouse, data vault and star schema
- Status: Accepted (owner, 2026-12-27)
- Context: this is a data warehousing course project, and dashboards that count rows in the live tables cannot show history or combine sources.
- Decision: a separate pipeline in `analytics/`, run on demand with one command. Each layer has one job:
  - Bronze (data lake): each run keeps an unchanged copy of every source as files.
  - Silver (lakehouse): Delta tables with checked types and rules, and time travel. Written only when the content changed.
  - Data vault (`vault` schema): joins the application, the room register and the work orders, and keeps every version. Insert-only.
  - Star schema (`mart` schema): four facts that share dimensions (Kimball bus), with type 2 history for rooms and departments.
- The warehouse is its own database, `warehouse`, in the local PostgreSQL container. The rule that our Supabase objects stay in `dwbi_project` (ADR-008) is unchanged; Supabase is only read, in a read-only transaction. A deployed application needs a hosted warehouse.
- Tools: `deltalake`, `duckdb`, `pyarrow` and dbt, in their own image. No Spark or Airflow: the data is small and the machine has under 6 GB of memory.
- Hub keys: departments, rooms and categories use the application's permanent id, because their names can be edited; issues and work orders use their number, which both sources share. The room register is matched by department code, building and room number.
- Extraction copies every table in full, except the status history (append-only and most of the volume): only new events are fetched, and all of them again when the total does not match the source.
- Bad rows in outside CSV files are set aside (`lake/quarantine`) and counted. Bad rows from the application stop the run.
- Publishing: the star schema is built as `mart_build`, tested, and swapped in as `mart` in one transaction. A failed test leaves the published data as it was. Vault rows loaded by a failed run stay.
- Privacy: extraction is an allowlist (`analytics/pipeline/app_source.py`). Names, emails, titles, descriptions, comments and reasons are not read; people become a keyed hash.
- CSV files are complete lists: an order that is no longer in any file stops counting (the vault keeps it). When two files repeat an order or a room version, the last file by name wins.
- Not covered by row-level security: `audit`, `dim_reporter` and `dim_vendor`. The API must show run records only to administrators and must not list reporters.
- Access: `warehouse_etl` owns everything; `warehouse_reader` (for the API) can only read `mart` and `audit`. Row-level security shows it no rows until the API sets a scope. That guards against a forgotten filter, not against a stolen login, which could set any scope.

### ADR-018: Sample data for the analytics demo
- Status: Accepted (owner, 2026-12-27).
- Context: the data warehouse needs history to analyse, and the live database had no issues.
- Decision: `python -m app.cli seed-sample` adds about 6,000 made-up issues over 18 months to the configured database, including the live one. Their status histories are checked against `workflow.check_transition` while they are generated. The assumptions (what breaks, when, how long repairs take) are in `backend/app/seed/sample/profiles.py`; they are invented, not measured.
- Marking: the reporters are "Sample Teacher" accounts at `@sample.invalid`, deactivated and with an unknown password. That is the only thing that identifies a sample issue, so do not rename those accounts. Every description also says "Sample data".
- Removal: `purge-sample` deletes the issues of those accounts, then the accounts. It stops if people changed a status, added comments or files, or marked a real issue as a duplicate of a sample one; `--force` overrides that. Issue numbers are not reused.
- Two more sources, a room register and repair work orders, exist only as CSV files written by `export-sample-sources` (`backend/sample_sources/`, not in Git).
- Consequences: chairmen see sample issues next to real ones until the purge. Purge before real use. `seed-sample` is refused when `APP_ENV` is `production`.

### ADR-019: Business intelligence in code, inside the application
- Status: Accepted (owner, 2026-12-27)
- Context: the course project needs what Power BI offers, and the owner asked for a coded alternative. Metabase and Superset need a separate login, their own access rules and more memory than the development machine has.
- Decision: an Analytics page in the application, drawn with the libraries already installed (Recharts, TanStack Query). No new dependency.
  - Every measure and dimension is defined once in `backend/app/analytics/semantic_model.py`. Reports name them; `query_builder.py` turns the names into star-join SQL. No SQL comes from the browser.
  - A chart that needs two facts queries each one and joins the results on shared dimensions (drill-across), so rows are never counted twice.
- The explorer (`POST /analytics/query`) takes one measure, one or two dimensions and filters, all by name.
  - `splits_by` in the semantic model decides which splits have a meaning. A repair has no status, so that split is refused.
  - The backlog is semi-additive: it needs weeks or days, and has no total over time. Adding days up would count an issue repeatedly.
  - Totals are queried from the data, not added up from the cells, so an average of averages never appears.
  - Limits: 400 rows and 40 columns on screen, 20,000 cells per question, 15 s per query.
  - A view lives in the page address. Access is checked for whoever opens the link.
  - The SQL behind an answer is returned to administrators only. It is for reading; the query that runs has its values bound.
- The monthly report compares a month with the one before. The backlog is taken on the month's last day. A month that is still running shows the earlier figures without a rate of change.
- The warehouse is a second, optional connection (`WAREHOUSE_DATABASE_URL`). When it is empty or unreachable, only the analytics routes answer 503 (`analytics_unavailable`); everything else keeps using live data.
- Access is checked twice: the service refuses a chairman any other department (403), and the warehouse's row-level security limits the query to the scope set for that request.
- Nested-loop joins are switched off for these queries. Row-level security hides row estimates from the planner, which then chose nested loops: 2.4 s for the classroom report instead of 0.09 s.
- Consequences: figures are as old as the last pipeline run, which every page states. The role dashboards still show live counts, so the two can differ until the next run.

### ADR-020: Three files per issue, and shared limits
- Status: Accepted (owner, 2026-12-28)
- Files: an issue holds at most 3 files, counting photos, videos and PDF documents together. It is a fixed rule (`MAX_FILES_PER_ISSUE` in `upload_service.py`, `MAX_FILES` in the frontend), not a setting. One count, taken while the issue row is locked, replaces the separate limits of 10 and 5. Issues that already have more keep them; nothing can be added until they are below the limit.
- Priority and category changes are kept in `issue_changes` with the person, the time and the old and new text, and shown in the issue's history. Changes made before this are not known.
- Attempts at sign-in, codes and password changes are counted in `rate_limit_hits` in PostgreSQL, not in memory, so all backend processes share the counts and a restart does not reset them. No new service such as Redis. A row holds a SHA-256 hash of the limit's name and the subject (address or email), and is deleted after its time window.
  - Codes and password changes are checked and counted in one step (advisory lock).
  - Sign-in checks before and counts after the password check, so guesses sent at the same instant can exceed the limit once per window, by at most the number of database connections the backend has open. Closing that would add several database round trips to every sign-in.
- Second tab: a refresh token used again within 10 seconds of its replacement, while the session is still live, gets a new access token and no refresh token. Later reuse still ends the session. Consequence: a stolen, just-replaced token is worth one access token (15 minutes at most, and it stops with the session).
- Waiting uploads are counted again when the file is saved, with the user's row locked, so parallel uploads cannot exceed `UPLOAD_MAX_PENDING_PER_USER`.

### ADR-021: Hosting on Vercel
- Status: Accepted (owner, 2026-12-28). Replaces EC2 and Nginx as the running deployment; `compose.prod.yaml` stays as an alternative.
- Decision: one Vercel project with two services (Vercel Services, a beta feature), set up in `vercel.json`. `/api/*` goes to FastAPI and everything else to Next.js, on one domain, so the sign-in cookies stay first-party. Functions run in Mumbai (`bom1`), next to the Supabase database.
- Database: the transaction pooler (port 6543), because each function instance holds connections and the session pooler allows few. `session.py` turns off prepared-statement reuse when it sees that port. Migrations still use the session pooler (port 5432).
- Email: a function may be frozen once its request ends, so `FinishBackgroundWorkMiddleware` keeps the request open until queued email is sent. The browser has its response by then.
- Uploads: the Hobby plan refuses request bodies over 4.5 MB, so files are limited to 4 MB there (`UPLOAD_MAX_BYTES` and `NEXT_PUBLIC_UPLOAD_MAX_MB`, which must match). The default stays 10 MB elsewhere. Uploading from the browser straight to Supabase Storage would lift the limit; not built.
- Consequences: the analytics pages need a hosted warehouse (ADR-022). Nginx's extra per-address limit on sign-in is gone; the application's own limits remain.

### ADR-022: Hosted warehouse on Neon
- Status: Accepted (owner, 2026-12-28)
- Context: the live site cannot reach the warehouse in the local PostgreSQL container (ADR-017).
- Decision: a second warehouse on Neon's free plan, added through the Vercel Marketplace (`dwbi-warehouse`, Singapore, the closest region it offers to Mumbai). Not in Supabase, where our objects stay in `dwbi_project` (ADR-008).
- The same pipeline fills it, from the same lake, through the `analytics-hosted` service. The local warehouse stays for development and the demo. Each has its own data, as old as its own last run.
- The website gets only the read-only `warehouse_reader` login. The admin login is in the local `.env` and in the Vercel project's development environment, not in production.
- Connections to it require encryption, taken from `sslmode` in the admin URL.
- Consequences: a run is started by hand from a computer that has the lake and the CSV files. The pseudonymised data of ADR-017 is now stored with Neon.

### ADR-023: Nightly refresh with GitHub Actions
- Status: Accepted (owner, 2026-12-29)
- Decision: `.github/workflows/refresh-warehouse.yml` runs the unchanged pipeline against the hosted warehouse at 02:17 Pakistan time. It can also be started by hand. Vercel Functions were not used: the pipeline needs dbt and DuckDB and several minutes.
- Each run starts with an empty lake, so it copies the whole status history instead of the new part. The history that matters is in the vault, in PostgreSQL. The lake's older versions exist only on the development machine.
- The CSV files are written again from the sample issues in every run, which gives the same files. The run stops if there are none, because it would otherwise publish without repair costs. So purging the sample data also means changing this job.
- The repository is public, and so are the logs. The job has no pull request trigger, may only read the repository, uses actions pinned to a commit, and hides hosts, user names and passwords.
- Consequences: five secrets are stored in GitHub, among them the application's full database login. The pipeline only reads with it, but a read-only login would be safer; not built. GitHub starts scheduled jobs late at busy times, and stops them in a public repository after 60 days without activity.

### ADR-024: Maintenance officers
- Status: Accepted (owner, 2027-01-02). Changes the workflow of ADR-014.
- Decision: a fourth role, `maintenance_officer`, without a department: a central office serves all 15. The chairman chooses the officer for each issue.
- `issue_assignments` holds who has the issue, the instructions and the number of workers. A partial unique index allows one active assignment per issue. Ended assignments stay as a record.
- An officer's access comes only from the active assignment, in the same query that scopes every other role. Nobody else's issues exist for them (404).
- The officer keeps reading access to finished jobs, until the issue is reopened.
- Someone who loses the role or is deactivated can no longer open their issues and is no longer notified. The assignment stays, so that the chairman sees it and can choose another officer or finish the work.
- Workers are a number, not named people: the university's workers have no accounts, and the chairman needs to know how many are on the job.
- Comments have a third visibility, `maintenance`, for the chairman, the officer and administrators. The chairman's private notes (`internal`) stay hidden from officers.
- The chairman can still start work without an officer. Otherwise approved issues would be stuck in a department until an officer account exists.
- In the warehouse, time with the officer before work starts counts as "waiting to start". No column was added to `issues`, so the nightly refresh works before and after the migration.

### ADR-025: Questions in everyday language
- Status: Accepted (owner, 2027-01-02).
- Decision: chairmen and administrators can ask the warehouse a question in English or Urdu ("What is the total number of classrooms?"). Teachers and maintenance officers cannot.
- The language model never writes a figure, a sentence or SQL. It fills in a form whose options are names from the semantic model and the application. The explorer (ADR-019) or the issue list answers, with their own department checks. So the assistant can misread a question, but it cannot invent a number or reach other data. Every answer shows how the question was understood, which words were not used, and a link to the same view in the explorer.
- LangGraph runs the steps: read, narrow, understand, check, look up. An answer that makes no sense goes back to the model with the reason, at most twice. Then the reader is asked to rephrase. LangChain connects the models.
- Plain words decide before the model does. A small model that chose freely misread about half of the first test questions. Now code finds names, periods, measures and comparisons, and the model is asked only what is still open. Most questions need no model at all. A short Urdu word list leads to the same rules.
- A question that names neither a subject nor a type of problem is refused by code, because small models find a figure for anything.
- Words that cannot be looked up are never dropped quietly. Exclusions ("not critical"), two periods, floors, thresholds and "how many rooms have ..." are refused with a hint on what to ask. Other unused words are shown with the answer.
- Issues in one state ("in progress", "rejected") are counted from the live list; all other figures come from the warehouse.
- Models: Ollama with `qwen3:0.6b` for local use, Gemini (`gemini-3.5-flash-lite`) for the live site, chosen with `AI_PROVIDER` and off by default. The application never changes from one to the other by itself. `lfm3:1.7b` was too slow on the development computer.
- With Gemini, the question, the one before it in a follow-up, and the names of problem types, room types and departments are sent to Google. Query results are not. The page says so.
- LangSmith tracing is switched off in code, whatever the environment says.
- Conversations are not stored. The browser sends the last look-up back for a follow-up, and the API checks it again like any other input.
- Room types come from the sample room register, so counts of classrooms and labs are sample figures.
- New packages: `langgraph`, `langchain-core`, `langchain-ollama`, `langchain-google-genai`. They are loaded with the first question, not when the API starts.

### ADR-026: Spoken reports
- Status: Accepted (owner, 2027-01-02).
- Decision: a teacher or chairman says or types a report in one go, in English or Urdu, and the report form fills itself in. The person checks it and submits it as before. The assistant saves and submits nothing.
- Speech is recognised by the browser, so no audio reaches the application. Some browsers send the sound to their maker, which the page says. Browsers without speech recognition show no microphone; typing works everywhere.
- Code finds the place, from the active buildings, floors and rooms of the person's own departments. A contradiction ("N4 in CS Labs", when N4 is in another building) or an unknown floor or room is shown with the choices, never guessed.
- The model writes only the title and the description, and suggests a category and a priority. Text is sent back once when it holds a number or place nobody said, strays from what was said, or copies the example. After that, the person's own words are used. They also stay below the model's text, so the chairman can compare.
- Only words about danger can make a report critical, because critical reports send the chairman an email.
- A report that names only a place does not reach the model, which would invent a problem. The form asks what is wrong.
- Nothing typed or chosen is overwritten. Only empty fields, ready-made category text and the values of an earlier draft are filled.
- Small models understand little Urdu, so a list of common repair words adds an English word-by-word reading. The same list serves the name search and the checks.
- Without a model, or when it is slow or its quota is used up, places and categories are still found by name.
- With Gemini, the text and the names and descriptions of the problem types go to Google. Names of places do not, unless the person says them.
- Uses of the model are limited per person and for everybody together, shared with the questions of ADR-025.
