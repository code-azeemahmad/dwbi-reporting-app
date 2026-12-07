# Security Requirements

## Security objectives

Protect personal accounts, private issue reports, department data, uploaded evidence, and privileged administrative operations.

## Authentication

- Email/password login.
- Hash passwords with pwdlib using Argon2.
- JWT access tokens and refresh-token rotation/revocation.
- Prefer HttpOnly, Secure, SameSite cookies for browser authentication where appropriate.
- Apply rate limiting to authentication endpoints.
- Support account activation/deactivation.
- Never log credentials, raw tokens, or sensitive authentication material.

## Authorization

- Implement RBAC in FastAPI.
- Scope roles to departments where applicable.
- Enforce department isolation in every issue, comment, image, assignment, notification, and dashboard query.
- Teacher/reporters see their own reports by default.
- Do not trust frontend route guards or client-provided role/department identifiers.
- Prevent IDOR and privilege escalation.
- Validate each status transition against actor role and current state.

## S3 and upload security

- Private bucket; block public access.
- Least-privilege IAM permissions.
- Short-lived presigned PUT/GET URLs.
- Server-generated unpredictable object keys; never use client filenames as keys.
- Validate allowed formats (JPEG, PNG, WebP), actual content/signature, file size, image count, object ownership, and issue association.
- Verify object existence and metadata at completion.
- Authorize issue access before generating GET URLs.
- Clean abandoned uploads.
- Delete objects only through authorized backend operations.
- Do not persist permanent public URLs or expose AWS credentials to frontend.

## Supabase (ADR-008)

- All application objects live in the `dwbi_project` schema of a shared Supabase instance; nothing is created in `public`.
- Every table has RLS enabled with a restrictive deny-all policy; `anon` and `authenticated` hold no privileges. Only the backend (table owner) and `service_role` can read data.
- The Supabase secret key and database password are server-side environment variables only; they never reach the frontend bundle or logs (storage errors log the status and error code, never the request).
- Image bucket `dwbi_project-images` is private; the browser gets only short-lived signed URLs after API authorisation.
- The test suite refuses a Supabase `TEST_DATABASE_URL`.

## Application security

- Validate all inputs with Pydantic/Zod and domain checks.
- Use safe ORM parameterization.
- Configure CORS narrowly.
- Use secure production cookie settings.
- Avoid leaking stack traces, secrets, or internal implementation details in API errors.
- Keep secrets in environment variables or an approved secret manager.
- Keep `.env` files out of version control; provide `.env.example` with names and placeholders only.
- Apply dependency updates and vulnerability checks through an agreed process.

## Auditability

- Record status history with actor, old/new status, timestamp, reason.
- Preserve relevant assignment and administrative history.
- Restrict internal comments from reporters.
- Log security-relevant events without logging secrets or private image URLs.

## Required security tests

- Cross-department issue access denied.
- Teacher cannot read another teacher's private report.
- Unauthorized role cannot approve/reject/assign/close.
- Internal comments hidden from reporters.
- Presigned URL cannot be issued for unauthorized issue.
- Upload completion cannot attach another user's object.
- Client cannot choose arbitrary S3 object key.
- Invalid status transitions rejected.
- Deactivated accounts cannot authenticate or perform protected actions.
