# Security Requirements

## Security objectives

Protect personal accounts, private issue reports, department data, uploaded evidence, and privileged administrative operations.

## Authentication

- Email/password login.
- Hash passwords with pwdlib using Argon2.
- JWT access tokens and refresh-token rotation/revocation.
- Prefer HttpOnly, Secure, SameSite cookies for browser authentication where appropriate.
- Apply rate limiting to authentication endpoints. Attempts are counted in PostgreSQL (`rate_limit_hits`, hashed subjects only), shared by all backend processes (ADR-020).
- Support account activation/deactivation.
- Never log credentials, raw tokens, or sensitive authentication material.
- Teacher self sign-up and password reset use emailed one-time codes (ADR-012): 6 random digits, stored only as a keyed HMAC, 10-minute expiry, 5 attempts, 60-second resend cooldown, per-IP limits. Only addresses on a department's domain list can sign up; the account exists only after the code is verified.
- No account enumeration: sign-up and forgot-password answer identically whether or not the address has an account (an existing owner gets a warning email instead of a code).
- Every access token names its session; requests are refused once that session is revoked or expired, so sign-out is immediate. Sessions end after 72 h idle and 7 days absolute. Password reset ends all sessions; password change ends all others. Both notify the owner by email.
- Browser session handling:
  - Sign-out always ends with a full page load of `/login`. This clears the previous user's pages, which Next.js keeps hidden in memory (`cacheComponents`), along with form values and cached data. Other tabs are told through a `BroadcastChannel` and follow.
  - Logout ends the session named by the refresh cookie, or failing that by the access token.
  - A 401 that persists after one refresh attempt signs the user out app-wide, with a "session ended" notice and a return link.
  - Pages restored from the browser's back/forward cache reload, so they are checked again.
  - Refresh-token rotation takes a cross-tab Web Lock, so two tabs never present the same token. A second use would be treated as theft and would end the session.
  - Sign-in, sign-up and password forms are emptied when their page is hidden. Signed-in users opening them are sent into the app.
- Inactivity sign-out: after 30 minutes without activity in any tab, the user is signed out everywhere, with a one-minute warning that offers "Stay signed in". Set the period with `NEXT_PUBLIC_IDLE_TIMEOUT_MINUTES`. The last activity time sits in `localStorage` and holds no credentials.
- API responses carry `Cache-Control: no-store` (unless an endpoint sets its own), so personal data is not kept in browser or proxy caches.
- Without SMTP outside local/test, code endpoints refuse with 503 rather than issue undeliverable codes. In local/test only, codes are logged for development.

## Authorization

- Implement RBAC in FastAPI.
- Scope roles to departments where applicable.
- Enforce department isolation in every issue, comment, image, notification, and dashboard query.
- Analytics (ADR-019): the service checks the department, then row-level security in the warehouse applies the same scope. The API signs in as `warehouse_reader`, which can only read `mart` and `audit`. Table, measure and filter names come from fixed lists; values are bound parameters. The explorer refuses unknown names and extra fields, and limits rows, cells and time. CSV cells that a spreadsheet could run as a formula are neutralised.
- Assistant (ADR-025): the language model only chooses names from a fixed form. The look-ups run through the explorer and the issue list, with the checks of the person who asks, so instructions hidden in a question cannot widen access. The context of a follow-up comes from the browser and is checked like any other input. Questions are limited per person and are not logged or stored.
- With `AI_PROVIDER=gemini`, questions and the names of problem types, room types and departments go to Google; query results do not. `GEMINI_API_KEY` stays on the server.
- Spoken reports (ADR-026): only teachers and chairmen can use them. Places come from their own departments, and nothing is saved until they submit the form, where the usual checks run again. The model has no tools, and its text is checked and shown before use. What was said is not logged. With Gemini, the text and the names and descriptions of problem types go to Google; the form says so and asks to leave out personal details.
- Speech recognition runs in the browser. Some browsers send the sound to their maker; the page says so. The application never receives audio. The microphone starts only with its button, and stops when the page is hidden or closed.
- Use of the language model is limited per person and for everybody together.
- The Ollama relay of the local stack listens on Docker's internal address, not on the network. Every container on the computer can use Ollama through it, without a password. It starts only with the `assistant` profile.
- Maintenance officers see only the issues assigned to them now; access ends with the assignment (ADR-024). Instructions and `maintenance` comments never reach the reporter, and `internal` comments never reach the officer.
- Teacher/reporters see their own reports by default.
- Do not trust frontend route guards or client-provided role/department identifiers.
- Prevent IDOR and privilege escalation.
- Validate each status transition against actor role and current state.

## S3 and upload security

- Private bucket; block public access.
- Least-privilege IAM permissions.
- Short-lived presigned PUT/GET URLs.
- Server-generated unpredictable object keys; never use client filenames as keys.
- Validate allowed formats (photos: JPEG, PNG, WebP; videos: MP4, WebM), actual content/signature, file size, image count, object ownership, and issue association.
- Videos are recognised by their content (H.264/ISO brands, WebM document type), never by name or declared type. The server limits size, not length; the 15-second limit is in the camera screen.
- The camera is on only while the camera screen is open, and so is the microphone, except for speech recognition (see above). Captures are not written to the device.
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

- PDF only: checked by the `%PDF-` file signature and the declared type, size-limited while streaming, counted in the limit of 3 files per issue, financial issues only.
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
- Preserve relevant administrative history.
- Restrict internal comments from reporters.
- Log security-relevant events without logging secrets or private image URLs.

## Required security tests

- Cross-department issue access denied.
- Teacher cannot read another teacher's private report.
- Unauthorized role cannot approve/reject/close.
- Internal comments hidden from reporters and maintenance officers.
- A maintenance officer cannot open an issue that is unassigned, taken back, or another officer's.
- The assistant refuses teachers and officers, other departments (also in the context of a follow-up), and questions beyond the limit.
- Report drafts refuse administrators and officers, and never name places of other departments or closed places.
- Presigned URL cannot be issued for unauthorized issue.
- Upload completion cannot attach another user's object.
- Client cannot choose arbitrary S3 object key.
- Invalid status transitions rejected.
- Deactivated accounts cannot authenticate or perform protected actions.
