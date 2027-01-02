# Deployment

## Vercel (live since 2026-12-28)

Address: https://facultyissues.vercel.app. Project `dwbi-reporting-app`; the reasons are in ADR-021. The first address, `dwbi-reporting-app.vercel.app`, redirects to it permanently (308).

It uses the same Supabase database and storage bucket as local development with `DATABASE_URL` set: changes made in one appear in the other.

**Every push to `main` is a release.** Vercel builds and publishes it by itself. It does not run migrations, so a new migration must be on the live database before its commit is pushed.

Release, from the repository root:

1. If there is a new migration, apply it first: `docker compose run --rm backend alembic upgrade head`. Back up the database before it. The migration must also suit the version that is still live.
2. Push to `main`, and follow the deployment with `vercel ls --prod`.
3. Check that `/api/v1/health/ready` answers `{"status":"ok","database":"ok"}`.

To release without a push, for example after changing a setting, use `vercel deploy --prod`. The CLI does not apply `.gitignore`: after changing `.vercelignore`, first check that `vercel deploy --prod --dry` lists no `.env` file. To undo a release: `vercel rollback <deployment-url>`.

Settings are production environment variables in the Vercel project (`vercel env ls`); a change needs a new deployment. Differences from `.env.production.example`:

| Variable | Value on Vercel |
| --- | --- |
| `DATABASE_URL` | Supabase transaction pooler, port 6543 |
| `CORS_ORIGINS`, `APP_PUBLIC_URL`, `NEXT_PUBLIC_API_BASE_URL` | the site address; change all three for a new domain |
| `UPLOAD_MAX_BYTES`, `NEXT_PUBLIC_UPLOAD_MAX_MB` | 4 MB, together |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | 5 and 5, per function instance |
| `WAREHOUSE_DATABASE_URL` | read-only login of the hosted warehouse on Neon (ADR-022) |
| `AI_PROVIDER`, `GEMINI_API_KEY` | `gemini`, and the key (ADR-025) |

Analytics shows the data of the last pipeline run. GitHub Actions runs it every night at about 02:17 Pakistan time (ADR-023). To refresh sooner, use **Run workflow** under Actions > Refresh warehouse, or:

```bash
gh workflow run refresh-warehouse.yml
```

If a run fails, the site keeps the last good data and GitHub emails the owner. Its secrets are `SOURCE_DATABASE_URL`, `WAREHOUSE_ADMIN_URL`, `WAREHOUSE_ETL_PASSWORD`, `WAREHOUSE_READER_PASSWORD` and `ANALYTICS_HASH_KEY`. They are copies of the values in `.env` (`DATABASE_URL` and `HOSTED_WAREHOUSE_ADMIN_URL` for the first two): change both together.

From the development machine, the same run is:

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
