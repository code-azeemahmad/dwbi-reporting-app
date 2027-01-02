import uuid

from app.schemas.common import Schema


class OfficerOut(Schema):
    id: uuid.UUID
    full_name: str
    # Issues they have that are not resolved yet.
    open_jobs: int
