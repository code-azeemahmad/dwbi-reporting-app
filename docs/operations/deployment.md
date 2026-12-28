# Deployment

## Vercel (live since 2026-12-28)

Address: https://dwbi-reporting-app.vercel.app. Project `dwbi-reporting-app`; the reasons are in ADR-021.

It uses the same Supabase database and storage bucket as local development with `DATABASE_URL` set: changes made in one appear in the other.

Release, from the repository root:

1. If there is a new migration, apply it first: `docker compose run --rm backend alembic upgrade head`. Vercel does not run migrations.
2. After changing `.vercelignore`, check that `vercel deploy --prod --dry` lists no `.env` file. The CLI does not apply `.gitignore`.
3. `vercel deploy --prod`
4. Check that `/api/v1/health/ready` answers `{"status":"ok","database":"ok"}`.

Pushing to GitHub does not deploy. To undo a release: `vercel rollback <deployment-url>`.

Settings are production environment variables in the Vercel project (`vercel env ls`); a change needs a new deployment. Differences from `.env.production.example`:

| Variable | Value on Vercel |
| --- | --- |
| `DATABASE_URL` | Supabase transaction pooler, port 6543 |
| `CORS_ORIGINS`, `APP_PUBLIC_URL`, `NEXT_PUBLIC_API_BASE_URL` | the site address; change all three for a new domain |
| `UPLOAD_MAX_BYTES`, `NEXT_PUBLIC_UPLOAD_MAX_MB` | 4 MB, together |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | 5 and 5, per function instance |
| `WAREHOUSE_DATABASE_URL` | read-only login of the hosted warehouse on Neon (ADR-022) |

Analytics shows the data of the last pipeline run. To refresh the live site, from the development machine:

```bash
docker compose --profile analytics run --rm analytics-hosted run
```

It needs `HOSTED_WAREHOUSE_ADMIN_URL` in `.env` (Vercel > Storage > `dwbi-warehouse`, the unpooled URL). No deployment is needed afterwards. A run sets both warehouse passwords from `.env`, so after changing `WAREHOUSE_READER_PASSWORD`, also update `WAREHOUSE_DATABASE_URL` in Vercel and deploy.

Preview deployments have no environment variables, so their API does not start.

## Alternative: own server

- AWS EC2.
- Dockerized application.
- Nginx reverse proxy.
- Valid HTTPS certificate (required: phone browsers allow the in-app camera only over HTTPS).
- Private AWS S3 bucket for image storage.

## Deployment checklist

- Build and scan production frontend/backend images.
- Configure production environment variables securely.
- Configure least-privilege IAM access for S3 operations.
- Enable S3 Block Public Access and appropriate encryption.
- Configure Nginx reverse proxy and request/body limits consistent with upload flow.
- Configure HTTPS and renewal monitoring.
- Run `python -m app.cli init-storage` so the bucket accepts the current file types.
- Apply Alembic migrations through a controlled release process.
- Verify health checks and logs.
- Test authentication, role access, department isolation, image upload/download, and issue lifecycle.
- Establish backups, restore testing, monitoring, and incident procedures.

## Authorization boundary

This document is a deployment specification only. No AWS account access, resource creation, DNS changes, deployment, or production database operation is authorized by the existence of this file. Obtain explicit user authorization for each such activity.
