"""Turns names from the semantic model into star-join queries. Values are always bound."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import ColumnElement, FromClause, Select, and_, select

from app.analytics import star_schema as s
from app.analytics.semantic_model import Dimension, Fact, Measure


@dataclass(frozen=True)
class Filters:
    """What the reader narrowed the page to. Dates apply to when an event happened."""

    department_id: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    building: str | None = None
    category_id: uuid.UUID | None = None
    priority: str | None = None
    room_id: uuid.UUID | None = None
    room_type: str | None = None


def date_key(day: date) -> int:
    return day.year * 10_000 + day.month * 100 + day.day


def _join(source: FromClause, fact: Fact, name: str, role: str | None) -> FromClause:
    f = fact.source.c
    match name:
        case "date":
            return source.join(s.dim_date, s.dim_date.c.date_key == f[fact.dates[role or ""]])
        case "department":
            current = s.dim_department.c.is_current
            same = s.dim_department.c.department_id == f.department_id
            return source.join(s.dim_department, and_(same, current))
        case "room":
            same_room = s.room_now.c.room_id == s.room_then.c.room_id
            return source.join(s.room_then, s.room_then.c.room_key == f.room_key).outerjoin(
                s.room_now, and_(same_room, s.room_now.c.is_current)
            )
        case "category":
            return source.join(s.dim_category, s.dim_category.c.category_key == f.category_key)
        case "priority":
            return source.join(s.dim_priority, s.dim_priority.c.priority_key == f.priority_key)
        case "status":
            return source.join(s.dim_status, s.dim_status.c.status_key == f.status_key)
        case "vendor":
            return source.join(s.dim_vendor, s.dim_vendor.c.vendor_key == f.vendor_key)
        case _:
            raise ValueError(f"unknown join: {name}")


def _in_building(fact: Fact, building: str) -> ColumnElement[bool]:
    if "room" in fact.contains:
        return fact.source.c.building == building
    then, now = s.room_then.alias("then_f"), s.room_now.alias("now_f")
    rooms = (
        select(then.c.room_key)
        .join(now, and_(now.c.room_id == then.c.room_id, now.c.is_current))
        .where(now.c.building == building)
    )
    return fact.source.c.room_key.in_(rooms)


def _in_room(fact: Fact, room_id: uuid.UUID) -> ColumnElement[bool]:
    if "room" in fact.contains:
        return fact.source.c.room_id == str(room_id)
    # Every version of the room, so that its history stays with it.
    versions = s.room_then.alias("then_r")
    keys = select(versions.c.room_key).where(versions.c.room_id == str(room_id))
    return fact.source.c.room_key.in_(keys)


def _is_room_type(fact: Fact, room_type: str) -> ColumnElement[bool]:
    """By what the room is today, like every other split by room."""
    if "room" in fact.contains:
        return fact.source.c.room_type == room_type
    then, now = s.room_then.alias("then_t"), s.room_now.alias("now_t")
    rooms = (
        select(then.c.room_key)
        .join(now, and_(now.c.room_id == then.c.room_id, now.c.is_current))
        .where(now.c.room_type == room_type)
    )
    return fact.source.c.room_key.in_(rooms)


def _has_priority(fact: Fact, priority: str) -> ColumnElement[bool]:
    keys = select(s.dim_priority.c.priority_key).where(s.dim_priority.c.priority == priority)
    if fact.has("priority_key"):
        return fact.source.c.priority_key.in_(keys)
    # Work orders carry no priority of their own: use that of the issue they belong to.
    issue = s.fct_issue.alias("issue_f")
    numbers = select(issue.c.issue_number).where(issue.c.priority_key.in_(keys))
    return fact.source.c.issue_number.in_(numbers)


def conditions(fact: Fact, filters: Filters, role: str | None) -> list[ColumnElement[bool]]:
    """A filter a fact has no dimension for does not apply to it (rooms have no priority)."""
    f = fact.source.c
    found = [] if fact.condition is None else [fact.condition]
    if filters.department_id is not None:
        found.append(f.department_id == str(filters.department_id))
    if role is not None:
        day = f[fact.dates[role]]
        if filters.date_from or filters.date_to:
            found.append(day > 0)  # -1 means "not yet"
        if filters.date_from:
            found.append(day >= date_key(filters.date_from))
        if filters.date_to:
            found.append(day <= date_key(filters.date_to))
    if filters.building is not None:
        found.append(_in_building(fact, filters.building))
    if filters.room_id is not None:
        found.append(_in_room(fact, filters.room_id))
    if filters.room_type is not None:
        found.append(_is_room_type(fact, filters.room_type))
    if filters.category_id is not None and fact.has("category_key"):
        keys = select(s.dim_category.c.category_key).where(
            s.dim_category.c.category_id == str(filters.category_id)
        )
        found.append(f.category_key.in_(keys))
    if filters.priority is not None and fact.has("issue_number"):
        found.append(_has_priority(fact, filters.priority))
    return found


def build(
    fact: Fact,
    role: str | None,
    dimensions: Sequence[Dimension],
    measures: Sequence[Measure],
    filters: Filters,
) -> Select:
    """Columns per dimension: key_n, text_n, order_n; then one per measure, by name."""
    source: FromClause = fact.source
    for name in dict.fromkeys(d.join for d in dimensions):
        if name not in fact.contains:
            source = _join(source, fact, name, role)
    columns, groups = [], []
    wheres = conditions(fact, filters, role)
    for i, d in enumerate(dimensions):
        order = d.text if d.order is None else d.order
        for prefix, expression in (("key", d.key), ("text", d.text), ("order", order)):
            columns.append(expression.label(f"{prefix}_{i}"))
            groups.append(columns[-1])
        if d.condition is not None:
            wheres.append(d.condition)
        if d.is_time:
            wheres.append(s.dim_date.c.date_key > 0)
    columns += [m.expression.label(m.name) for m in measures]
    return select(*columns).select_from(source).where(*wheres).group_by(*groups)
