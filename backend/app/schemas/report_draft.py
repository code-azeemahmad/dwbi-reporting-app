"""A spoken or typed report turned into a filled-in form (ADR-026)."""

import uuid
from typing import Annotated

from pydantic import StringConstraints

from app.models.enums import IssuePriority
from app.schemas.common import InputSchema, Schema

Said = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1500)]


class ReportDraftRequest(InputSchema):
    text: Said


class DraftPlace(Schema):
    department_id: uuid.UUID
    building_id: uuid.UUID
    floor_id: uuid.UUID | None
    room_id: uuid.UUID | None
    label: str


class ReportDraft(Schema):
    """A suggestion for the form. Nothing is saved until the reporter submits it."""

    place: DraftPlace | None
    # When the place is unclear or contradicts itself: what it could be, and why.
    place_options: list[DraftPlace]
    place_note: str | None
    category_id: uuid.UUID | None
    # None: only a place was named, so the reporter still has to say what is wrong.
    priority: IssuePriority | None
    title: str | None
    description: str | None
    # False: no model was available, or its text could not be used.
    written_by_model: bool
