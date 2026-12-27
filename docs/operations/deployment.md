# Deployment Requirements

## Initial target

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
