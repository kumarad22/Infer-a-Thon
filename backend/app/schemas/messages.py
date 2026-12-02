from datetime import datetime
from uuid import UUID

from typing import Literal

from pydantic import Field

from app.schemas.common import APIModel


class InterpretationFact(APIModel):
    label: str
    value: str
    basis: Literal["STATED", "INFERRED", "CALCULATED"]


class AgentSummary(APIModel):
    facts: list[InterpretationFact] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    draft_status: str | None = None


class MessageCreate(APIModel):
    sender_member_id: UUID
    content: str = Field(min_length=1, max_length=10000)
    expense_draft_id: UUID | None = None


class MessageRead(APIModel):
    id: UUID
    sender_member_id: UUID
    content: str
    agent_response: str | None = None
    agent_summary: AgentSummary | None = None
    expense_draft_id: UUID | None = None
    message_type: str
    processing_status: str
    created_at: datetime
