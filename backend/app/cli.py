"""Operational commands.

    python -m app.cli seed [--demo]     initial organization/categories (+ admin, demo users)
    python -m app.cli cleanup-uploads   delete expired, never-attached uploads
    python -m app.cli init-storage      create or update the private Supabase bucket
    python -m app.cli seed-sample       add made-up issues for the analytics demo (ADR-018)
    python -m app.cli export-sample-sources   write the CSV files that go with them
    python -m app.cli purge-sample      remove the made-up issues and their teachers

Admin credentials come from SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD and demo-user
password from SEED_DEMO_PASSWORD. Values are never printed.
"""

import argparse
import asyncio
import os
import sys
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import build_engine, build_sessionmaker
from app.seed import seeder
from app.seed.sample import loader as sample_loader
from app.seed.sample import sources as sample_sources
from app.seed.sample.generator import DEFAULT_COUNT
from app.services.document_service import PDF_TYPE
from app.services.storage import build_storage
from app.services.upload_service import ALLOWED_TYPES, cleanup_expired_uploads

MIN_PASSWORD_LENGTH = 10
SAMPLE_SOURCES_DIR = Path("sample_sources")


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


async def _with_sample_db(action: Callable[[AsyncSession], Awaitable[None]]) -> None:
    """Run a sample-data command, printing which database it touches."""
    settings = get_settings()
    engine = build_engine(settings)
    print(f"database: {engine.url.host}/{engine.url.database}")
    try:
        async with build_sessionmaker(engine)() as db:
            await action(db)
    except sample_loader.SampleDataError as exc:
        sys.exit(str(exc))
    finally:
        await engine.dispose()


async def _seed_sample(count: int) -> None:
    if get_settings().app_env == "production":
        sys.exit("Refusing to create sample data in production")

    async def action(db: AsyncSession) -> None:
        loaded = await sample_loader.seed_sample(db, now=datetime.now(UTC), count=count)
        await db.commit()
        print(f"sample issues added: {loaded}")

    await _with_sample_db(action)


async def _export_sample_sources(directory: Path) -> None:
    async def action(db: AsyncSession) -> None:
        for path in await sample_sources.export_sources(db, directory):
            print(f"wrote {path}")

    await _with_sample_db(action)


async def _purge_sample(force: bool) -> None:
    storage = build_storage(get_settings())

    async def action(db: AsyncSession) -> None:
        result = await sample_loader.purge_sample(db, storage, force=force)
        print(f"removed {result.issues} sample issues and {result.users} sample teachers")

    try:
        await _with_sample_db(action)
    finally:
        await storage.aclose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    seed = sub.add_parser("seed", help="seed initial data")
    seed.add_argument("--demo", action="store_true", help="also create local demo users")
    sub.add_parser("cleanup-uploads", help="delete expired pending uploads")
    sub.add_parser("init-storage", help="create or update the private Supabase bucket")
    seed_sample = sub.add_parser("seed-sample", help="add made-up issues for the demo")
    seed_sample.add_argument("--count", type=int, default=DEFAULT_COUNT)
    export = sub.add_parser("export-sample-sources", help="write the sample CSV sources")
    export.add_argument("--out", type=Path, default=SAMPLE_SOURCES_DIR)
    purge = sub.add_parser("purge-sample", help="remove the sample issues and teachers")
    purge.add_argument(
        "--force", action="store_true", help="also remove comments and files people added to them"
    )
    args = parser.parse_args()
    configure_logging(get_settings().log_level)
    if args.command == "seed":
        asyncio.run(_seed(args.demo))
    elif args.command == "init-storage":
        asyncio.run(_init_storage())
    elif args.command == "seed-sample":
        asyncio.run(_seed_sample(args.count))
    elif args.command == "export-sample-sources":
        args.out.mkdir(parents=True, exist_ok=True)
        asyncio.run(_export_sample_sources(args.out))
    elif args.command == "purge-sample":
        asyncio.run(_purge_sample(args.force))
    else:
        asyncio.run(_cleanup())


if __name__ == "__main__":
    main()
