from typing import Literal

from pydantic import BaseModel


class MentionedMemberValue(BaseModel):
    name: str
    value: str | None


class ExpenseMessageAnalysis(BaseModel):
    """Structured extraction only; this model never decides whether an action is authorized."""

    intent: Literal["NEW_EXPENSE", "UPDATE_DRAFT", "EXISTING_EXPENSE_CHANGE", "OTHER"]
    title: str | None
    amount_rupees: str | None
    expense_date: str | None
    has_date_reference: bool
    expense_day_of_month: int | None
    payer_names: list[MentionedMemberValue]
    participant_names: list[MentionedMemberValue]
    split_mode: Literal[
        "EQUAL",
        "PERCENTAGE",
        "BY_SHARE",
        "CUSTOM_PERCENTAGE",
        "CUSTOM_SHARE",
        "CUSTOM_AMOUNT",
        "FIXED_PLUS_EQUAL_REMAINDER",
    ] | None
    fixed_shares: list[MentionedMemberValue]
    fixed_share_unit: Literal["PERCENTAGE", "CUSTOM_AMOUNT"] | None
    remainder_member_names: list[str]
    payer_split_mode: Literal[
        "EQUAL",
        "PERCENTAGE",
        "BY_SHARE",
        "CUSTOM_PERCENTAGE",
        "CUSTOM_SHARE",
        "CUSTOM_AMOUNT",
    ] | None
    clarification_fields: list[str]
