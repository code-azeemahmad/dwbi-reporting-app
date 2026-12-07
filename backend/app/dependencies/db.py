"""Database session dependency."""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.email_service import attach_outbox, link_base


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    state = request.app.state
    async with state.sessionmaker() as session:
        attach_outbox(session, getattr(state, "mailer", None), link_base(state.settings))
        yield session
