import uuid
from datetime import datetime

from app.schemas.common import Schema


class NotificationOut(Schema):
    id: uuid.UUID
    issue_id: uuid.UUID | None
    issue_number: str | None
    title: str
    message: str
    is_read: bool
    created_at: datetime


class UnreadCount(Schema):
    unread: int
