"""Filling in the report form from what a reporter said (ADR-026). Saves nothing."""

import asyncio
import logging
import uuid
from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.assistant.llm import FormFiller
from app.assistant.names import Name, NameIndex
from app.assistant.places import Place, names_of
from app.assistant.report_form import CategoryInfo, instructions
from app.assistant.report_graph import Draft, Tools, draft
from app.core.config import Settings
from app.core.errors import PermissionDeniedError
from app.core.permissions import REPORTER_ROLES, Principal
from app.models import Building, Department, Floor, IssueCategory, Room
from app.models.enums import IssuePriority
from app.schemas.report_draft import DraftPlace, ReportDraft
from app.services import rate_limit
from app.services.assistant_names import examples

logger = logging.getLogger(__name__)
TOO_MANY = "This was used many times in a short time. Please wait, or fill in the form below."


def own_departments(principal: Principal) -> frozenset[uuid.UUID]:
    """Where this person may report issues. Refuses everybody else."""
    departments = principal.departments_with(*REPORTER_ROLES)
    if not departments:
        raise PermissionDeniedError("Only teachers and chairmen report issues")
    return departments


async def _places(db: AsyncSession, departments: frozenset[uuid.UUID]) -> list[Place]:
    """The active buildings, floors and rooms, which are those the form also offers."""
    building = (Building.department_id, Building.id, Building.name)
    floor = (*building, Floor.id, Floor.name)
    here = (
        Building.department_id.in_(departments),
        Department.is_active,
        Building.is_active,
    )
    buildings = select(*building).join(Department, Department.id == Building.department_id)
    floors = (
        select(*floor)
        .join(Building, Building.id == Floor.building_id)
        .join(Department, Department.id == Building.department_id)
        .where(Floor.is_active)
    )
    rooms = (
        select(*floor, Room.id, Room.room_number, Room.room_name)
        .join(Floor, Floor.id == Room.floor_id)
        .join(Building, Building.id == Floor.building_id)
        .join(Department, Department.id == Building.department_id)
        .where(Floor.is_active, Room.is_active)
    )
    found = []
    for query in (buildings, floors, rooms):
        for row in (await db.execute(query.where(*here))).all():
            found.append(Place(*(str(v) if isinstance(v, uuid.UUID) else v for v in row)))
    return found


async def _categories(db: AsyncSession) -> tuple[CategoryInfo, ...]:
    c = IssueCategory
    rows = await db.execute(
        select(c.id, c.name, c.description, c.template_title).where(c.is_active).order_by(c.name)
    )
    return tuple(CategoryInfo(str(i), *rest) for i, *rest in rows.all())


async def warm_up_instructions(db: AsyncSession) -> str:
    return instructions(await _categories(db))


def _place_out(place: Place) -> DraftPlace:
    return DraftPlace.model_validate(place)


def _response(result: Draft) -> ReportDraft:
    location, written = result.location, result.written
    return ReportDraft(
        place=_place_out(location.found) if location.found else None,
        place_options=[_place_out(p) for p in location.options],
        place_note=location.note,
        category_id=uuid.UUID(written.category) if written and written.category else None,
        priority=IssuePriority(written.priority) if written else None,
        title=written.title if written else None,
        description=written.description if written else None,
        written_by_model=result.by_model,
    )


async def draft_report(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    filler: FormFiller | None,
    limits: tuple[rate_limit.Check, ...],
    said: str,
) -> ReportDraft:
    departments = own_departments(principal)
    await rate_limit.take(db, TOO_MANY, *limits)
    places, categories = await _places(db, departments), await _categories(db)
    await db.commit()  # gives the connection back while the model thinks
    names = [
        *names_of(places),
        *(Name("category", c.id, c.name, also=examples(c.description)) for c in categories),
    ]
    tools = Tools(
        filler=filler if categories else None,
        index=NameIndex(names),
        places={p.most_exact_id: p for p in places},
        categories=categories,
    )
    try:
        # For all tries together, so that the answer comes before the server's own limit.
        async with asyncio.timeout(settings.ai_timeout_seconds):
            return _response(await draft(tools, said))
    except TimeoutError:
        logger.warning("report draft: the model took too long")
        return _response(await draft(replace(tools, filler=None), said))
