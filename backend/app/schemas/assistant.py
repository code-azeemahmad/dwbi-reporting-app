"""Questions to the assistant and its answers (ADR-025)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, field_validator

from app.analytics.explorer import EXPLORER_MEASURES
from app.analytics.semantic_model import DIMENSIONS
from app.assistant.states import StateName
from app.schemas.analytics import ExploreQuery, ExploreResult, ModelName
from app.schemas.common import InputSchema, Schema
from app.schemas.issue import IssueListItem

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]

Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]


class LimitRef(InputSchema):
    kind: Literal["department", "building", "room", "category", "room_type", "priority"]
    id: Annotated[str, Field(max_length=200)]


class Context(InputSchema):
    """What was looked up last, so that "and last year?" can be understood. Names only."""

    question: Question
    task: Literal["figure", "list_issues", "members"]
    measure: ModelName
    split_by: ModelName | None = None
    then_by: ModelName | None = None
    limits: Annotated[list[LimitRef], Field(max_length=10)] = []
    date_from: Day | None = None
    date_to: Day | None = None
    period_label: Annotated[str | None, Field(max_length=60)] = None
    state: StateName | None = None
    lowest: bool = False

    @field_validator("measure")
    @classmethod
    def known_measure(cls, value: str) -> str:
        if value not in EXPLORER_MEASURES:
            raise ValueError("Unknown measure")
        return value

    @field_validator("split_by", "then_by")
    @classmethod
    def known_split(cls, value: str | None) -> str | None:
        if value is not None and value not in DIMENSIONS:
            raise ValueError("Unknown split")
        return value


class AskRequest(InputSchema):
    question: Question
    previous: Context | None = None


class Understood(Schema):
    label: str
    value: str


class AnswerPart(Schema):
    sentence: str
    # How the question was read, in the reader's words.
    understood: list[Understood]
    # A figure or comparison, with the same question as it can be opened in the explorer.
    result: ExploreResult | None = None
    query: ExploreQuery | None = None
    # Or individual issues: the first few, and how many there are.
    issues: list[IssueListItem] | None = None
    issue_total: int | None = None


class AskResponse(Schema):
    status: Literal["answered", "unclear", "not_allowed", "unsupported"]
    # What to say when there is no answer.
    message: str | None = None
    parts: list[AnswerPart] = []
    # Words of the question that had no influence on the answer.
    unused: list[str] = []
    context: Context | None = None


class AssistantStatus(Schema):
    available: bool
    # Where the text goes: "gemini" means it leaves the university's computers.
    provider: Literal["none", "ollama", "gemini"]
