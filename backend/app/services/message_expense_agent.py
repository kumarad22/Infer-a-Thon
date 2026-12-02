import json
import logging
from decimal import Decimal, InvalidOperation
from typing import Any

from google import genai
from google.genai import types
from pydantic import ValidationError

from app.core.config import settings
from app.models import GroupMember
from app.schemas.ai import ExpenseMessageAnalysis, MentionedMemberValue
from app.schemas.expenses import AllocationInput


logger = logging.getLogger(__name__)


class MessageAnalysisError(Exception):
    """The provider could not return a usable structured analysis."""


def analyze_expense_message(
    text: str,
    *,
    context: dict[str, Any],
) -> ExpenseMessageAnalysis:
    if not settings.gemini_api_key or not settings.gemini_model:
        logger.error("Gemini is not configured: GEMINI_API_KEY or GEMINI_MODEL is missing.")
        raise MessageAnalysisError("Gemini is not configured.")

    prompt = (
        "Extract possible shared-expense details from the user's group chat. The message may "
        "be in Hindi, Hinglish, or informal/misspelled language; interpret meaning across "
        "languages and transliterations. For example, 'maine aur Ashvi ne pani puri khayi' "
        "means the current sender and Ashvi consumed the expense; 'maine pay kiya/paise diye' "
        "means the sender paid. Eating/using something alone does not identify who paid. "
        "If only a day number is stated, return it in expense_day_of_month; the backend will "
        "resolve it only when exactly one date with that day falls in the trip range. Do not "
        "invent dates or members. Use CURRENT_SENDER for 'main/maine', 'I', or 'me'. "
        "For 'everyone', 'all of us', 'pure trip', or 'whole trip', include all active group "
        "members as participants. When the user says 'half for me, rest equally', use "
        "FIXED_PLUS_EQUAL_REMAINDER: put the fixed member and percentage/amount in "
        "fixed_shares, and list people who receive the remainder in remainder_member_names. "
        "'The rest' excludes fixed-share members unless the user explicitly includes them. "
        "For example, '20k cab, I paid, half my share and the rest equally among everyone "
        "else on the trip' means a 50 percent fixed share for CURRENT_SENDER and an equal "
        "remainder across the other active group members. 'Half' is an expense share, not "
        "a second payer contribution. "
        "If an expense_draft is supplied, classify an answer/correction as UPDATE_DRAFT and "
        "return the merged facts, preserving earlier values unless explicitly corrected. "
        "If a draft is not supplied, classify a new proposal as NEW_EXPENSE. Requests to edit, "
        "remove, dispute, or resolve an existing submitted expense are EXISTING_EXPENSE_CHANGE. "
        "Ordinary chat is OTHER. Use exact active member display names or aliases. "
        "If no split method is stated, use EQUAL. Payer contribution mode is separate from "
        "who owes the expense. For custom amounts, values are rupees; percentage values must "
        "sum to 100; weights are relative. Leave unstated values null. Return only schema fields.\n\n"
        f"Group and member context: {json.dumps(context, ensure_ascii=False)}\n"
        f"Latest message: {json.dumps(text, ensure_ascii=False)}"
    )
    try:
        with genai.Client(api_key=settings.gemini_api_key) as client:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ExpenseMessageAnalysis,
                    temperature=0,
                ),
            )
        if not response.text:
            raise MessageAnalysisError("Gemini returned no structured response.")
        return ExpenseMessageAnalysis.model_validate_json(response.text)
    except MessageAnalysisError:
        raise
    except (ValidationError, ValueError, TypeError) as error:
        logger.exception("Gemini returned invalid structured data.")
        raise MessageAnalysisError("Gemini returned invalid structured data.") from error
    except Exception as error:
        logger.exception("Gemini request failed while analyzing a group message.")
        raise MessageAnalysisError("Gemini request failed.") from error


def member_name_map(members: list[GroupMember]) -> dict[str, GroupMember | None]:
    matches: dict[str, GroupMember | None] = {}
    for member in members:
        for label in [member.display_name, *(alias.alias for alias in member.aliases)]:
            key = label.strip().casefold()
            if key in matches and matches[key] is not member:
                matches[key] = None
            else:
                matches[key] = member
    return matches


def resolve_member_names(
    entries: list[MentionedMemberValue],
    name_map: dict[str, GroupMember | None],
    sender: GroupMember,
) -> tuple[list[GroupMember], list[str]]:
    resolved: list[GroupMember] = []
    missing: list[str] = []
    for entry in entries:
        name = entry.name.strip()
        member = sender if name.casefold() in {"current_sender", "sender", "me", "i"} else name_map.get(name.casefold())
        if member is None:
            missing.append(name or "member")
        elif member.id not in {known.id for known in resolved}:
            resolved.append(member)
    return resolved, missing


def resolve_allocation_values(
    entries: list[MentionedMemberValue],
    members: list[GroupMember],
    mode: str,
    *,
    amount_total_paise: int,
) -> tuple[str, list[AllocationInput]]:
    type_by_mode = {
        "EQUAL": "EQUAL",
        "PERCENTAGE": "PERCENTAGE",
        "CUSTOM_PERCENTAGE": "PERCENTAGE",
        "BY_SHARE": "WEIGHT",
        "CUSTOM_SHARE": "WEIGHT",
        "CUSTOM_AMOUNT": "CUSTOM_AMOUNT",
    }
    allocation_type = type_by_mode[mode]
    if allocation_type == "EQUAL":
        return allocation_type, []
    if len(entries) != len(members):
        raise ValueError("Split details must include a value for every selected member.")
    values: list[AllocationInput] = []
    for entry, member in zip(entries, members, strict=True):
        if entry.value is None:
            raise ValueError(f"A split value is needed for {member.display_name}.")
        try:
            value = Decimal(entry.value)
        except InvalidOperation as error:
            raise ValueError("A split value was not a valid number.") from error
        if allocation_type == "CUSTOM_AMOUNT":
            paise = value * Decimal(100)
            if paise != paise.to_integral_value():
                raise ValueError("Custom amounts must have at most two decimal places.")
            value = paise
        values.append(AllocationInput(member_id=member.id, value=value))
    if allocation_type == "PERCENTAGE" and sum((item.value for item in values), Decimal(0)) != Decimal(100):
        raise ValueError("The split percentages must total 100%.")
    if allocation_type == "CUSTOM_AMOUNT" and sum((item.value for item in values), Decimal(0)) != amount_total_paise:
        raise ValueError("The member amounts must add up to the expense total.")
    return allocation_type, values
