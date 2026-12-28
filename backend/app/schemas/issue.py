import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.models.enums import CommentVisibility, IssuePriority, IssueStatus, TrackedField
from app.schemas.common import InputSchema, Schema

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
# Entries from before ADR-014 may name the removed "assigned" step.
HistoryStatus = IssueStatus | Literal["assigned"]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class IssueCreate(InputSchema):
    department_id: uuid.UUID
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    room_id: uuid.UUID | None = None
    category_id: uuid.UUID
    title: Title
    description: Body
    priority: IssuePriority = IssuePriority.MEDIUM
    estimated_cost: Money | None = None
    requested_budget: Money | None = None
    justification: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] | None
    ) = None
    upload_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)


class IssueUpdate(InputSchema):
    title: Title | None = None
    description: Body | None = None
    priority: IssuePriority | None = None
    category_id: uuid.UUID | None = None
    estimated_cost: Money | None = None
    requested_budget: Money | None = None
    justification: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] | None
    ) = None


class StatusChange(InputSchema):
    status: IssueStatus
    reason: Reason | None = None
    duplicate_of_id: uuid.UUID | None = None


class Ref(Schema):
    id: uuid.UUID
    name: str


class DepartmentRef(Ref):
    code: str


class CategoryRef(Ref):
    is_financial: bool


class PersonRef(Schema):
    id: uuid.UUID
    full_name: str


class IssueRef(Schema):
    id: uuid.UUID
    issue_number: str


class IssuePermissions(Schema):
    allowed_transitions: list[IssueStatus]
    can_edit: bool
    can_comment: bool
    can_comment_internal: bool
    can_add_images: bool
    can_remove_any_image: bool
    can_add_documents: bool
    can_set_priority: bool


class IssueListItem(Schema):
    id: uuid.UUID
    issue_number: str
    title: str
    status: IssueStatus
    priority: IssuePriority
    department_code: str
    category_name: str
    location: str
    reporter_name: str
    created_at: datetime
    updated_at: datetime
    is_delayed: bool


class IssueDetail(Schema):
    id: uuid.UUID
    issue_number: str
    title: str
    description: str
    status: IssueStatus
    priority: IssuePriority
    department: DepartmentRef
    building: Ref | None
    floor: Ref | None
    room: Ref | None
    category: CategoryRef
    reporter: PersonRef
    estimated_cost: Decimal | None
    requested_budget: Decimal | None
    justification: str | None
    duplicate_of: IssueRef | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    closed_at: datetime | None
    is_delayed: bool
    image_count: int
    remaining_files: int
    permissions: IssuePermissions


class StatusHistoryOut(Schema):
    id: uuid.UUID
    old_status: HistoryStatus | None
    new_status: HistoryStatus
    reason: str | None
    changed_by: PersonRef
    created_at: datetime


class IssueChangeOut(Schema):
    id: uuid.UUID
    field: TrackedField
    old_value: str
    new_value: str
    changed_by: PersonRef
    created_at: datetime


class AttachImages(InputSchema):
    upload_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class ImageOut(Schema):
    id: uuid.UUID
    original_filename: str
    content_type: str
    file_size: int
    uploaded_by: PersonRef
    created_at: datetime
    # Short-lived link; None when the stored file is missing (shown as unavailable).
    url: str | None


class DocumentOut(ImageOut):
    """Same shape as an image; `url` is a short-lived download link."""


class UploadOut(Schema):
    id: uuid.UUID
    original_filename: str
    content_type: str
    file_size: int
    expires_at: datetime
    preview_url: str


class CommentCreate(InputSchema):
    content: Body
    visibility: CommentVisibility = CommentVisibility.REPORTER_VISIBLE


class CommentOut(Schema):
    id: uuid.UUID
    content: str
    visibility: CommentVisibility
    author: PersonRef
    created_at: datetime
