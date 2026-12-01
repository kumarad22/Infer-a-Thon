from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import APIModel


class MessageCreate(APIModel):
    sender_member_id: UUID
    content: str = Field(min_length=1, max_length=10000)


class MessageRead(APIModel):
    id: UUID
    sender_member_id: UUID
    content: str
    message_type: str
    processing_status: str
    created_at: datetime
