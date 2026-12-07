# Security and privacy rules

- Enforce authorization in FastAPI for every protected operation; frontend checks are UX only.
- Enforce department-level isolation and reporter privacy at query/service boundaries.
- Prevent IDOR, privilege escalation, mass assignment, and unauthorized cross-department access.
- Use Argon2 password hashing; never log passwords, tokens, secrets, or sensitive image URLs.
- Prefer HttpOnly, Secure, SameSite cookies for browser credentials where the selected auth design supports them.
- Keep S3 private; use short-lived presigned URLs and least-privilege IAM.
- Validate image MIME type and file signature, size, count, ownership, and association.
- Never use client-provided filenames as object keys.
- Keep secrets in environment/secret management, not source control or frontend bundles.
- Validate all untrusted input and use parameterized ORM/database operations.
- Record auditable status transitions and privileged actions.
