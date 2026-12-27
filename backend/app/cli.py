"""Operational commands.

    python -m app.cli seed [--demo]     initial organization/categories (+ admin, demo users)
    python -m app.cli cleanup-uploads   delete expired, never-attached uploads
    python -m app.cli init-storage      create or update the private Supabase bucket

Admin credentials come from SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD and demo-user
password from SEED_DEMO_PASSWORD. Values are never printed.
"""

import argparse
import asyncio
import os
import sys

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import build_engine, build_sessionmaker
from app.seed import seeder
from app.services.document_service import PDF_TYPE
from app.services.storage import build_storage
from app.services.upload_service import ALLOWED_TYPES, cleanup_expired_uploads

MIN_PASSWORD_LENGTH = 10


def _password(var: str) -> str | None:
    value = os.environ.get(var) or None
    if value is not None and len(value) < MIN_PASSWORD_LENGTH:
        sys.exit(f"{var} must be at least {MIN_PASSWORD_LENGTH} characters")
    return value


async def _seed(demo: bool) -> None:
    settings = get_settings()
    if demo and settings.app_env == "production":
        sys.exit("Refusing to create demo users in production")
    engine = build_engine(settings)
    try:
        async with build_sessionmaker(engine)() as db:
            departments = await seeder.seed_organization(db)
            await seeder.seed_categories(db)
            admin_email = os.environ.get("SEED_ADMIN_EMAIL")
            admin_password = _password("SEED_ADMIN_PASSWORD")
            if admin_email and admin_password:
                created = await seeder.seed_admin(db, admin_email, admin_password)
                print(f"admin account {'created' if created else 'already present'}")
            else:
                print("SEED_ADMIN_EMAIL/SEED_ADMIN_PASSWORD not set; no admin created")
            if demo:
                demo_password = _password("SEED_DEMO_PASSWORD")
                if not demo_password:
                    sys.exit("SEED_DEMO_PASSWORD is required for --demo")
                count = await seeder.seed_demo_users(db, departments, demo_password)
                print(f"demo users created: {count}")
            await db.commit()
            print("seed complete")
    finally:
        await engine.dispose()


async def _cleanup() -> None:
    settings = get_settings()
    engine = build_engine(settings)
    try:
        async with build_sessionmaker(engine)() as db:
            storage = build_storage(settings)
            try:
                removed = await cleanup_expired_uploads(db, storage)
            finally:
                await storage.aclose()
            print(f"removed {removed} expired uploads")
    finally:
        await engine.dispose()


async def _init_storage() -> None:
    settings = get_settings()
    if settings.storage_backend != "supabase":
        sys.exit("STORAGE_BACKEND is not 'supabase'; nothing to create")
    from app.services.supabase_storage import SupabaseObjectStorage

    storage = SupabaseObjectStorage.from_settings(settings)
    try:
        created = await storage.ensure_bucket(settings.upload_max_bytes, [*ALLOWED_TYPES, PDF_TYPE])
    finally:
        await storage.aclose()
    state = "created" if created else "already present; rules updated"
    print(f"private bucket {settings.supabase_storage_bucket!r} {state}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    seed = sub.add_parser("seed", help="seed initial data")
    seed.add_argument("--demo", action="store_true", help="also create local demo users")
    sub.add_parser("cleanup-uploads", help="delete expired pending uploads")
    sub.add_parser("init-storage", help="create or update the private Supabase bucket")
    args = parser.parse_args()
    configure_logging(get_settings().log_level)
    if args.command == "seed":
        asyncio.run(_seed(args.demo))
    elif args.command == "init-storage":
        asyncio.run(_init_storage())
    else:
        asyncio.run(_cleanup())


if __name__ == "__main__":
    main()
