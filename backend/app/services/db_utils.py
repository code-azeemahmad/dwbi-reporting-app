"""Small shared persistence helpers."""

from typing import Any

from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError


async def commit_or_conflict(db: AsyncSession, message: str) -> None:
    """Commit, translating uniqueness/foreign-key violations into a 409."""
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(message) from exc


async def flush_or_conflict(db: AsyncSession, message: str) -> None:
    """Flush pending changes, translating constraint violations into a 409."""
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(message) from exc


def apply_changes(entity: Any, changes: BaseModel) -> None:
    """Copy explicitly-provided fields from an update schema onto an entity."""
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(entity, field, value)
