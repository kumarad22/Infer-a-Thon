from datetime import datetime
from uuid import UUID

from app.schemas.common import APIModel


class InvitationCreate(APIModel):
    member_id: UUID


class InvitationRead(APIModel):
    id: UUID
    group_id: UUID
    member_id: UUID
    reference: str
    status: str
    created_at: datetime
    accepted_at: datetime | None
