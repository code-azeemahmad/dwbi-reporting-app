# API Design

The OpenAPI schema is served by the backend at `/docs` and `/openapi.json`; it is the authoritative contract. This page records conventions and the authorization model, which OpenAPI does not express.

## Conventions

- Prefix: `/api/v1`. JSON request and response bodies use Pydantic schemas; ORM objects are never serialized directly.
- Request bodies reject unknown fields (`extra=forbid`), which prevents mass assignment.
- **Error envelope** for every error: `{"error": {"code": "<machine_code>", "message": "<human text>", "details": <object|null>}}`.
  Generic codes: `bad_request`, `not_authenticated`, `permission_denied`, `not_found`, `conflict`, `invalid_transition`, `validation_error`, `rate_limited`. Specific codes include `invalid_credentials`, `file_too_large`, `bad_type`, `invalid_uploads` and `too_many_files`.
- **Pagination**: `page` (from 1) and `page_size` (1–100, default 20). Responses look like `{"items": [...], "total", "page", "page_size"}`.
- **Anti-IDOR**: a resource the caller may not see returns `404`, not `403`, so its existence is not revealed. `403` is used when the caller can see the resource but may not perform the action.
- **CSRF**: authentication uses HttpOnly `SameSite=Lax` cookies. In addition, a state-changing request whose `Origin` header is not in `CORS_ORIGINS` gets `403` (browsers always send `Origin` on such requests; non-browser clients without one are allowed).

## Authentication

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/login` | Sets the `access_token` cookie (path `/`, 15 min) and the `refresh_token` cookie (path `/api/v1/auth`, 7 days). Rate-limited per IP and email. |
| POST | `/auth/refresh` | Rotates the refresh token. Reuse of a rotated token revokes that whole session family. |
| POST | `/auth/logout` | Revokes the refresh token and clears both cookies. |
| GET | `/auth/me` | Current user and their role grants (`role`, `department_id`). |

A `Bearer` access token in the `Authorization` header is also accepted, for API clients.

## Endpoints

| Area | Endpoints | Access |
|---|---|---|
| Health | `GET /health`, `GET /health/ready` (503 when the DB is unreachable) | Public |
| Users | `GET/POST /users`, `GET/PATCH /users/{id}`, `PATCH /users/{id}/status` | System admin. All departmental roles of a user must be in one department (422); a second chairman for a department gets 409 |
| Organization | `GET/POST /departments`, `/buildings`, `/floors`, `/rooms`, `/categories`; `PATCH /{collection}/{id}` | Reads: any signed-in user. Writes: system admin |
| Issues | `POST /issues` | Teacher or chairman of the issue's department |
| Issues | `GET /issues` with filters `status`, `priority`, `department_id`, `building_id`, `floor_id`, `room_id`, `category_id`, `q`, `reported_by_me`, `delayed`, and `sort` (`±created_at`, `±updated_at`, `±priority`, `status`) | Scoped by visibility (below) |
| Issues | `GET/PATCH /issues/{id}`, `PATCH /issues/{id}/status`, `GET /issues/{id}/history` (status), `GET /issues/{id}/changes` (priority, category, officer and workers) | Visibility, then the field-level and transition rules |
| Maintenance | `GET /maintenance/officers` (with the number of open jobs) | Chairman |
| Maintenance | `POST /issues/{id}/assignment` (`{"officer_id", "instructions"?}`: send, or move to another officer) | The department's chairman |
| Maintenance | `PATCH /issues/{id}/assignment` (`{"worker_count", "note"?}`) | The officer who has the issue, while work is running |
| Uploads | `POST /uploads` (multipart `file`), `DELETE /uploads/{id}` | Any reporter; owner only |
| Images | `GET/POST /issues/{id}/images` (`{"upload_ids": [...]}`), `DELETE /issues/{id}/images/{image_id}` | Visibility; uploader or the department's chairman |
| Files | `GET /files/{token}` (signed, short-lived; not in OpenAPI) | Possession of a valid signature |
| Comments | `GET/POST /issues/{id}/comments` | Visibility; teachers see and post only `reporter_visible` comments, officers also `maintenance` |
| Notifications | `GET /notifications`, `GET /notifications/unread-count`, `PATCH /notifications/{id}/read`, `PATCH /notifications/read-all` | Own notifications only |
| Dashboards | `GET /dashboard/{teacher,management,chairman,maintenance,admin}` | Matching role (`management` is the chairman's issue queue, `chairman` the analytics); data scoped to the caller's departments |
| Analytics | `GET /analytics/{overview,classrooms,problems,performance,costs}` with filters `department_id`, `date_from`, `date_to`, `building`, `category_id`, `priority` | Chairman: own department only (403 for another). System admin: all. Teacher: 403 |
| Analytics | `GET /analytics/filters` (choices for the filters), `GET /analytics/export/{table}` (CSV, same filters) | As above; tables that compare departments are for the system admin |
| Analytics | `GET /analytics/model` (what can be asked), `POST /analytics/query` and `/query/csv` (`{"measure", "rows", "columns"?, "filters"?}`, names from the model only; anything else 422) | As above; the `department` dimension and the `sql` in the answer are for the system admin |
| Analytics | `GET /analytics/monthly` with `month` (`YYYY-MM`, default the last complete month) and `department_id` | As above |
| Analytics | `GET /analytics/departments`, `GET /analytics/pipeline` | System admin |
| Assistant | `GET /assistant/status` with `use` (`questions` or `reports`; also loads the local model), `POST /assistant/ask` (`{"question", "previous"?}`; `previous` is the `context` of the last answer) | As analytics; `use=reports` as the next row. 30 uses per person in 10 minutes, and 300 by everybody together (429) |
| Assistant | `POST /assistant/report-draft` (`{"text"}`, 5 to 1500 characters) | Teacher and chairman, for their own departments. Shares the limits above |

Analytics read the data warehouse, not the live tables (ADR-019). `meta` in each report gives the date of the data and whether it includes sample data. Without a warehouse these routes answer 503 with code `analytics_unavailable`. `POST /analytics/query` also accepts the filters `room_id` and `room_type`.

The assistant (ADR-025) answers with `status` `answered`, `unclear`, `not_allowed` or `unsupported`. Each of the `parts` of an answer has a sentence, how the question was `understood`, and either a `result` with its `query` for the explorer, or the first `issues`. `unused` lists words that had no influence. Without a model the answer is 503 with code `assistant_unavailable`.

A report draft (ADR-026) is a suggestion for the form; nothing is saved. `place` holds the ids for the form. When the place is unclear it is null, `place_options` lists the choices and `place_note` says why. `title`, `description` and `priority` are null when only a place was named. `written_by_model` is false when the person's own words were used, which is also the answer without a model.

### Issue visibility (`issue_access.visible_issues_clause`)

- System admin: all issues.
- Chairman: every issue in their department.
- Maintenance officer: only issues assigned to them now (ADR-024).
- Teacher: only issues they reported.

### Image upload flow (ADR-005, ADR-P001)

1. `POST /uploads` checks the file's magic bytes (JPEG, PNG, WebP, MP4 or WebM only), the size limit (10 MiB; 4 MiB on Vercel) and the per-user pending limit. It stores the file under a server-generated key and returns an `upload_id`.
2. `POST /issues` (or `POST /issues/{id}/images`) with `upload_ids` attaches the uploads in the same transaction. An issue holds at most 3 files, counting photos, videos and PDF documents together; more are refused with `too_many_files`. `remaining_files` in the issue says how many still fit.
3. Responses contain signed `url`s that expire after `SIGNED_URL_TTL_SECONDS`. Object keys and storage paths are never exposed.
4. Unattached uploads older than `UPLOAD_PENDING_TTL_HOURS` are removed by `python -m app.cli cleanup-uploads`.

Status transitions and who may perform them: see `docs/workflows/issue-lifecycle.md` and ADR-014 in `docs/architecture/decisions.md`.
