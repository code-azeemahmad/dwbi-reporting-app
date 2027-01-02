"""Questions in everyday language, for chairmen and administrators (ADR-025).

The assistant has two tools, both of which already decide what this person may see: the
explorer (warehouse) and the issue list (live).
"""

import asyncio
import uuid
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics.query_builder import Filters
from app.assistant import answers
from app.assistant.llm import AssistantUnavailableError, FormFiller
from app.assistant.look_up import LookUp
from app.assistant.names import NameIndex
from app.assistant.periods import Period
from app.assistant.question_graph import Tools, answer
from app.assistant.states import OPEN, RESOLVED, STATES
from app.core import campus
from app.core.config import Settings
from app.core.permissions import Principal
from app.db.warehouse import AnalyticsUnavailableError, Warehouse
from app.models.enums import IssuePriority, IssueStatus, RoleName
from app.schemas.analytics import ExploreFilters, ExploreQuery
from app.schemas.assistant import (
    AnswerPart,
    AskRequest,
    AskResponse,
    Context,
    LimitRef,
    Understood,
)
from app.schemas.common import PageParams
from app.services import assistant_names as names
from app.services import explorer_service, issue_service, rate_limit
from app.services.analytics_service import authorise
from app.services.issue_service import IssueFilters

ISSUES_SHOWN = 5
TOO_MANY = "You have asked many questions in a short time. Please wait a few minutes."

Dated = Literal["created_at", "resolved_at", "closed_at"]


def _listed(look_up: LookUp) -> tuple[str, list[IssueStatus] | None, Dated]:
    """Which issues to list: a word for the reader, their statuses, and the date that counts."""
    delayed = look_up.measure == "delayed"
    if look_up.state:
        word = f"delayed {look_up.state}" if delayed else look_up.state
        dated: Dated = "closed_at" if look_up.state == "closed" else "created_at"
        return word, [STATES[look_up.state].status], dated
    if delayed:
        return "delayed", None, "created_at"
    if look_up.measure == "open":
        return "open", OPEN, "created_at"
    if look_up.measure == "resolved_in_period":
        return "resolved", RESOLVED, "resolved_at"
    return "", None, "created_at"


def _id(look_up: LookUp, kind: str) -> str | None:
    name = look_up.limit(kind)
    return name.id if name else None


def _explore_query(look_up: LookUp) -> ExploreQuery:
    building, period = look_up.limit("building"), look_up.period
    place = look_up.limit("room") or building
    return ExploreQuery(
        measure=look_up.measure,
        rows=look_up.rows,
        columns=look_up.then_by,
        filters=ExploreFilters(
            # Of several departments, the one the place is in.
            department_id=_id(look_up, "department") or (place.department if place else None),
            building=building.label if building else None,
            room_id=_id(look_up, "room"),
            room_type=_id(look_up, "room_type"),
            category_id=_id(look_up, "category"),
            priority=_id(look_up, "priority"),
            date_from=period.start if period else None,
            date_to=period.end if period else None,
        ),
    )


async def _figure(warehouse: Warehouse, principal: Principal, look_up: LookUp) -> AnswerPart:
    query = _explore_query(look_up)
    result = await explorer_service.explore(warehouse, principal, query)
    understood = answers.understood(look_up)
    if not principal.is_admin and len(principal.departments_with(RoleName.CHAIRMAN)) > 1:
        name = result.meta.department_name or "Unknown"
        understood = [*understood, Understood(label="Department", value=name)]
    return AnswerPart(
        sentence=answers.sentence(look_up, result),
        understood=understood,
        result=result,
        query=query,
    )


async def _issues(
    db: AsyncSession,
    settings: Settings,
    principal: Principal,
    look_up: LookUp,
    room_ids: list[uuid.UUID] | None,
) -> AnswerPart:
    word, statuses, dated_by = _listed(look_up)
    priority, period = look_up.limit("priority"), look_up.period
    page = await issue_service.list_issues(
        db,
        settings,
        principal,
        IssueFilters(
            status=statuses,
            delayed=look_up.measure == "delayed",
            priority=[IssuePriority(priority.id)] if priority else None,
            department_id=_id(look_up, "department"),
            building_id=_id(look_up, "building"),
            room_id=_id(look_up, "room"),
            category_id=_id(look_up, "category"),
            room_ids=room_ids,
            from_day=period.start if period else None,
            to_day=period.end if period else None,
            dated_by=dated_by,
            sort="-priority",
        ),
        PageParams(page_size=ISSUES_SHOWN),
    )
    return AnswerPart(
        sentence=answers.issues_sentence(
            look_up, page.total, word, by_report_date=dated_by == "created_at"
        ),
        understood=answers.understood(look_up, listed=word),
        issues=page.items,
        issue_total=page.total,
    )


def _previous(given: Context | None, known: NameIndex) -> tuple[str, LookUp] | None:
    """The last look-up as the browser sent it back. Names it does not know are left out."""
    if given is None:
        return None
    by_key = {n.key: n for n in known.names}
    limits = tuple(n for r in given.limits if (n := by_key.get((r.kind, r.id))))
    period = None
    if given.date_from and given.date_to and given.period_label:
        period = Period(given.date_from, given.date_to, given.period_label)
    look_up = LookUp(
        given.task,
        given.measure,
        given.split_by,
        given.then_by,
        limits=limits,
        period=period,
        state=given.state,
        lowest=given.lowest,
    )
    return given.question, look_up


def _context(question: str, look_ups: tuple[LookUp, ...]) -> Context:
    look_up = look_ups[0]
    period = look_up.period
    # "Labs and classrooms" were two look-ups: a follow-up is about both.
    limits = {n.key: n for one in look_ups for n in one.limits}
    return Context(
        question=question,
        task=look_up.task,  # type: ignore[arg-type]  # never "unsupported" once answered
        measure=look_up.measure,
        split_by=look_up.split_by,
        then_by=look_up.then_by,
        limits=[LimitRef(kind=n.kind, id=n.id) for n in limits.values()],
        date_from=period.start if period else None,
        date_to=period.end if period else None,
        period_label=period.label if period else None,
        state=look_up.state,
        lowest=look_up.lowest,
    )


async def ask(
    db: AsyncSession,
    settings: Settings,
    warehouse: Warehouse,
    principal: Principal,
    filler: FormFiller | None,
    limit: rate_limit.RateLimit,
    request: AskRequest,
) -> AskResponse:
    access = authorise(principal, Filters())  # refuses teachers and officers
    if filler is None:
        raise AssistantUnavailableError
    await rate_limit.take(db, TOO_MANY, (limit, str(principal.id)))
    own = None if principal.is_admin else principal.departments_with(RoleName.CHAIRMAN)
    try:
        room_types = await names.room_type_names(warehouse, access.scope)
    except AnalyticsUnavailableError:
        room_types = []  # lists of issues are live and still work
    known = [
        *await names.department_names(db),
        *await names.category_names(db),
        *await names.place_names(db, None if own is None else frozenset(own)),
        *room_types,
        *names.PRIORITY_NAMES,
    ]
    await db.commit()  # gives the connection back while the model thinks
    index = NameIndex(known)

    async def look_up(found: LookUp) -> AnswerPart:
        if found.task != "list_issues":
            return await _figure(warehouse, principal, found)
        kind = found.limit("room_type")
        rooms = await names.rooms_of_type(warehouse, access.scope, kind.id) if kind else None
        return await _issues(db, settings, principal, found, rooms)

    tools = Tools(
        filler=filler,
        index=index,
        admin=principal.is_admin,
        departments=None if own is None else frozenset(map(str, own)),
        today=campus.today(),
        look_up=look_up,
    )
    try:
        # For all tries together, so that the answer comes before the server's own limit.
        async with asyncio.timeout(settings.ai_timeout_seconds):
            answered = await answer(tools, request.question, _previous(request.previous, index))
    except TimeoutError as error:
        raise AssistantUnavailableError from error
    if not answered.look_ups:
        return answered.response
    context = _context(request.question, answered.look_ups)
    return answered.response.model_copy(update={"context": context})
