from datetime import date, datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import APIModel


class ExpenseCreate(APIModel):
    title: str = Field(min_length=1, max_length=140)
    total_amount_paise: int = Field(gt=0)
    payer_member_id: UUID
    created_by_member_id: UUID
    participant_member_ids: list[UUID] = Field(min_length=1, max_length=100)
    expense_date: date


class ExpenseDecision(APIModel):
    member_id: UUID
    version_number: int = Field(gt=0)
    comments: str | None = Field(default=None, max_length=2000)


class ExpenseAllocationRead(APIModel):
    member_id: UUID
    member_name: str
    share_amount_paise: int
    allocation_method: str


class ExpenseRead(APIModel):
    id: UUID
    group_id: UUID
    title: str
    total_amount_paise: int
    currency: str
    payer_member_id: UUID
    payer_name: str
    created_by_member_id: UUID
    expense_date: date
    allocation_type: str
    status: str
    current_version: int
    created_at: datetime
    confirmed_at: datetime | None
    approval_status: str
    allocations: list[ExpenseAllocationRead]
