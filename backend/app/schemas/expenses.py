from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import APIModel


AllocationType = Literal["EQUAL", "WEIGHT", "PERCENTAGE", "CUSTOM_AMOUNT"]
AllocationMode = Literal["EQUAL", "PERCENTAGE", "BY_SHARE", "CUSTOM_PERCENTAGE", "CUSTOM_SHARE", "CUSTOM_AMOUNT"]


class AllocationInput(APIModel):
    member_id: UUID
    # CUSTOM_AMOUNT values are integer paise; percentages and weights may be zero.
    value: Decimal = Field(ge=0)


class ExpenseCreate(APIModel):
    title: str = Field(min_length=1, max_length=140)
    total_amount_paise: int = Field(gt=0)
    payer_member_id: UUID
    payer_member_ids: list[UUID] = Field(default_factory=list, max_length=100)
    payer_allocation_type: AllocationType = "EQUAL"
    payer_allocation_mode: AllocationMode | None = None
    payer_allocation_values: list[AllocationInput] = Field(default_factory=list, max_length=100)
    created_by_member_id: UUID
    participant_member_ids: list[UUID] = Field(min_length=1, max_length=100)
    expense_date: date
    allocation_type: AllocationType = "EQUAL"
    allocation_mode: AllocationMode | None = None
    allocation_values: list[AllocationInput] = Field(default_factory=list, max_length=100)


class ExpenseDecision(APIModel):
    member_id: UUID
    version_number: int = Field(gt=0)
    comments: str | None = Field(default=None, max_length=2000)


class ExpenseRevision(APIModel):
    member_id: UUID
    version_number: int = Field(gt=0)
    payer_member_id: UUID
    payer_member_ids: list[UUID] = Field(default_factory=list, max_length=100)
    payer_allocation_type: AllocationType = "EQUAL"
    payer_allocation_mode: AllocationMode | None = None
    payer_allocation_values: list[AllocationInput] = Field(default_factory=list, max_length=100)
    title: str = Field(min_length=1, max_length=140)
    total_amount_paise: int = Field(gt=0)
    participant_member_ids: list[UUID] = Field(min_length=1, max_length=100)
    expense_date: date
    allocation_type: AllocationType = "EQUAL"
    allocation_mode: AllocationMode | None = None
    allocation_values: list[AllocationInput] = Field(default_factory=list, max_length=100)


class DisputeCreate(APIModel):
    member_id: UUID
    description: str = Field(min_length=5, max_length=4000)


class DisputeUpdate(APIModel):
    member_id: UUID
    description: str = Field(min_length=5, max_length=4000)


class DisputeManage(APIModel):
    member_id: UUID


class ExpenseManage(APIModel):
    member_id: UUID


class ExpenseAllocationRead(APIModel):
    member_id: UUID
    member_name: str
    share_amount_paise: int
    allocation_method: str
    split_value: str | None
    split_value_source: str


class ExpensePayerAllocationRead(APIModel):
    member_id: UUID
    member_name: str
    amount_paise: int
    allocation_method: str
    split_value: str | None
    split_value_source: str


class ExpenseApprovalRead(APIModel):
    member_id: UUID
    member_name: str
    approval_type: str
    status: str


class ExpenseVersionRead(APIModel):
    version_number: int
    title: str
    total_amount_paise: int
    expense_date: date
    allocation_type: str
    allocation_mode: str
    payer_allocation_type: str
    payer_allocation_mode: str
    change_reason: str | None
    is_dormant: bool
    created_at: datetime
    allocations: list[ExpenseAllocationRead]
    payer_allocations: list[ExpensePayerAllocationRead]


class DisputeRead(APIModel):
    id: UUID
    raised_by_member_id: UUID
    raised_by_name: str
    description: str
    status: str
    created_at: datetime
    resolved_at: datetime | None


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
    allocation_mode: str
    payer_allocation_type: str
    payer_allocation_mode: str
    status: str
    current_version: int
    confirmed_version: int | None
    created_at: datetime
    confirmed_at: datetime | None
    approval_status: str
    allocations: list[ExpenseAllocationRead]
    payer_allocations: list[ExpensePayerAllocationRead]
    approvals: list[ExpenseApprovalRead]
    versions: list[ExpenseVersionRead]
    disputes: list[DisputeRead]
