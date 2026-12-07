# API Design

The OpenAPI schema is served by the backend at `/docs` and `/openapi.json`; it is the authoritative contract. This page records conventions and the authorization model, which OpenAPI does not express.

## Conventions

- Prefix: `/api/v1`. JSON request and response bodies use Pydantic schemas; ORM objects are never serialized directly.
- Request bodies reject unknown fields (`extra=forbid`), which prevents mass assignment.
- **Error envelope** for every error: `{"error": {"code": "<machine_code>", "message": "<human text>", "details": <object|null>}}`.
  Generic codes: `bad_request`, `not_authenticated`, `permission_denied`, `not_found`, `conflict`, `invalid_transition`, `validation_error`, `rate_limited`. Specific codes include `invalid_credentials`, `chairman_approval_required`, `file_too_large`, `bad_type` and `invalid_uploads`.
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
| Users | `GET/POST /users`, `GET/PATCH /users/{id}`, `PATCH /users/{id}/status` | System admin |
| Users | `GET /users/maintenance-staff?department_id=` | Officers and chairmen of that department, and admins |
| Organization | `GET/POST /departments`, `/buildings`, `/floors`, `/rooms`, `/categories`; `PATCH /{collection}/{id}` | Reads: any signed-in user. Writes: system admin |
| Issues | `POST /issues` | Teacher, officer or chairman of the issue's department |
| Issues | `GET /issues` with filters `status`, `priority`, `department_id`, `building_id`, `floor_id`, `room_id`, `category_id`, `q`, `reported_by_me`, `assigned_to_me`, `delayed`, and `sort` (`±created_at`, `±updated_at`, `±priority`, `status`) | Scoped by visibility (below) |
| Issues | `GET/PATCH /issues/{id}`, `PATCH /issues/{id}/status`, `GET /issues/{id}/history` | Visibility, then the field-level and transition rules |
| Uploads | `POST /uploads` (multipart `file`), `DELETE /uploads/{id}` | Any reporter; owner only |
| Images | `GET/POST /issues/{id}/images` (`{"upload_ids": [...]}`), `DELETE /issues/{id}/images/{image_id}` | Visibility; uploader or department managers |
| Files | `GET /files/{token}` (signed, short-lived; not in OpenAPI) | Possession of a valid signature |
| Comments | `GET/POST /issues/{id}/comments` | Visibility; teachers see and post only `reporter_visible` comments |
| Assignments | `GET/POST /issues/{id}/assignments` | Officer or chairman of the department |
| Notifications | `GET /notifications`, `GET /notifications/unread-count`, `PATCH /notifications/{id}/read`, `PATCH /notifications/read-all` | Own notifications only |
| Dashboards | `GET /dashboard/{teacher,officer,chairman,maintenance,admin}` | Matching role; data scoped to the caller's departments |

### Issue visibility (`issue_access.visible_issues_clause`)

- System admin: all issues.
- Officer or chairman: every issue in the departments where they hold that role.
- Maintenance staff: issues in their departments that are currently assigned to them.
- Teacher: only issues they reported.

### Image upload flow (ADR-005, ADR-P001)

1. `POST /uploads` checks the file's magic bytes (JPEG, PNG or WebP only), the size limit (10 MiB) and the per-user pending limit. It stores the file under a server-generated key and returns an `upload_id`.
2. `POST /issues` (or `POST /issues/{id}/images`) with `upload_ids` attaches the uploads in the same transaction. At most 10 images per issue.
3. Responses contain signed `url`s that expire after `SIGNED_URL_TTL_SECONDS`. Object keys and storage paths are never exposed.
4. Unattached uploads older than `UPLOAD_PENDING_TTL_HOURS` are removed by `python -m app.cli cleanup-uploads`.

Status transitions and who may perform them: see `docs/workflows/issue-lifecycle.md` and ADR-006 in `docs/architecture/decisions.md`.
