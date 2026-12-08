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
- Teacher self sign-up and password reset use emailed one-time codes (ADR-012): 6 random digits, stored only as a keyed HMAC, 10-minute expiry, 5 attempts, 60-second resend cooldown, per-IP limits. Only addresses on a department's domain list can sign up; the account exists only after the code is verified.
- No account enumeration: sign-up and forgot-password answer identically whether or not the address has an account (an existing owner gets a warning email instead of a code).
- Every access token names its session; requests are refused once that session is revoked or expired, so sign-out is immediate. Sessions end after 72 h idle and 7 days absolute. Password reset ends all sessions; password change ends all others. Both notify the owner by email.
- Without SMTP outside local/test, code endpoints refuse with 503 rather than issue undeliverable codes. In local/test only, codes are logged for development.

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

## Supporting documents (ADR-010)

- PDF only: checked by the `%PDF-` file signature and the declared type, size-limited while streaming, at most 5 per issue, financial issues only.
- Server-generated object keys under `documents/`; client file names are sanitized and used only as the download name.
- Links are short-lived and force a download (`Content-Disposition: attachment`) both for local signed URLs and Supabase (`download=`), so a PDF is never rendered inline on the API origin. Local file responses keep `nosniff` and a sandboxing CSP.
- Listing re-authorizes the issue first (404 for issues the user cannot see), like images.

## Email (ADR-011)

- SMTP credentials are server-only settings (`SMTP_PASSWORD` is a secret) and are never logged. Delivery errors are logged by exception type and message count only.
- Sent only after the database commit, never to the acting user or deactivated accounts. Subject and recipient headers reject line breaks (header injection).
- Emails carry what the recipient can already see in the app: issue number, title, status, the reporter-visible reason, and a link. Internal comments are never emailed.
- `SMTP_SECURITY=none` is refused in production. Tests pin `SMTP_HOST` to empty and never send email.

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
