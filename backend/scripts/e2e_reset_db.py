"""Drop and recreate the isolated browser-E2E database (used by scripts/e2e.sh).

Refuses to run unless E2E_DATABASE_URL names a local database whose name ends in
`_e2e`, so it can never touch the development, test or Supabase databases.
"""

import asyncio
import os
import sys

from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

LOCAL_HOSTS = {"db", "localhost", "127.0.0.1"}
REQUIRED_SUFFIX = "_e2e"


async def reset(url_text: str) -> None:
    url = make_url(url_text)
    name = url.database or ""
    if not name.endswith(REQUIRED_SUFFIX) or url.host not in LOCAL_HOSTS:
        sys.exit(f"refusing: E2E database must be local and end in '{REQUIRED_SUFFIX}'")
    admin = create_async_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as conn:
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            await conn.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        await admin.dispose()
    print(f"reset database {name}")


if __name__ == "__main__":
    asyncio.run(reset(os.environ["E2E_DATABASE_URL"]))
