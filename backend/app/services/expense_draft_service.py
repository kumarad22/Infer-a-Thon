"""Persist and resolve expense drafts gathered through group chat."""

from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import logging
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import ExpenseDraft, Group, GroupMember
from app.schemas.ai import ExpenseMessageAnalysis, MentionedMemberValue
from app.schemas.expenses import AllocationInput, ExpenseCreate
from app.services.expense_service import create_expense
from app.services.message_expense_agent import (
    MessageAnalysisError,
    analyze_expense_message,
    member_name_map,
    resolve_allocation_values,
    resolve_member_names,
)


INDIA_TZ = ZoneInfo("Asia/Kolkata")
COLLECTING = "COLLECTING_DETAILS"
logger = logging.getLogger(__name__)


def _resolve_day(day: int | None, group: Group) -> date | None:
    if day is None or not 1 <= day <= 31:
        return None
    matches: list[date] = []
    year, month = group.trip_start_date.year, group.trip_start_date.month
    while (year, month) <= (group.trip_end_date.year, group.trip_end_date.month):
        try:
            candidate = date(year, month, day)
            if group.trip_start_date <= candidate <= group.trip_end_date:
                matches.append(candidate)
        except ValueError:
            pass
        if month == 12:
            year, month = year + 1, 1
        else:
            month += 1
    return matches[0] if len(matches) == 1 else None


def _id_list(value: Any) -> list[UUID]:
    if not isinstance(value, list):
        return []
    result: list[UUID] = []
    for item in value:
        try:
            member_id = UUID(str(item))
        except (TypeError, ValueError):
            continue
        if member_id not in result:
            result.append(member_id)
    return result


def _read_allocations(value: Any) -> list[AllocationInput]:
    result: list[AllocationInput] = []
    if not isinstance(value, list):
        return result
    for item in value:
        if not isinstance(item, dict):
            continue
        try:
            result.append(AllocationInput(member_id=UUID(str(item["member_id"])), value=Decimal(str(item["value"]))))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            continue
    return result


def _store_allocations(values: list[AllocationInput]) -> list[dict[str, str]]:
    return [
        {"member_id": str(item.member_id), "value": format(item.value.normalize(), "f")}
        for item in values
    ]


def _resolve_named_values(
    entries: list[MentionedMemberValue],
    member_map: dict[str, GroupMember | None],
    sender: GroupMember,
) -> tuple[list[tuple[GroupMember, str | None]], bool]:
    resolved: list[tuple[GroupMember, str | None]] = []
    unresolved = False
    for entry in entries:
        name = entry.name.strip()
        member = sender if name.casefold() in {"current_sender", "sender", "me", "i"} else member_map.get(name.casefold())
        if member is None:
            unresolved = True
        elif member.id not in {existing.id for existing, _ in resolved}:
            resolved.append((member, entry.value))
    return resolved, unresolved


def _fixed_plus_remainder(
    analysis: ExpenseMessageAnalysis,
    participants: list[GroupMember],
    member_map: dict[str, GroupMember | None],
    sender: GroupMember,
    total_paise: int | None,
) -> tuple[str | None, list[AllocationInput], list[str]]:
    missing: list[str] = []
    fixed, unresolved_fixed = _resolve_named_values(analysis.fixed_shares, member_map, sender)
    remainder_members: list[GroupMember] = []
    unresolved_remainder = False
    for name in analysis.remainder_member_names:
        member = sender if name.casefold() in {"current_sender", "me", "i"} else member_map.get(name.strip().casefold())
        if member is None:
            unresolved_remainder = True
        elif member.id not in {existing.id for existing in remainder_members}:
            remainder_members.append(member)

    if unresolved_fixed or not fixed:
        missing.append("fixed_share_members")
    if unresolved_remainder or not remainder_members:
        missing.append("remainder_members")
    if analysis.fixed_share_unit is None:
        missing.append("fixed_share_unit")
    if any(value is None for _, value in fixed):
        missing.append("fixed_share_values")
    if total_paise is None:
        missing.append("amount")
    if missing:
        return None, [], missing

    assert analysis.fixed_share_unit is not None and total_paise is not None
    participants_by_id = {member.id: member for member in participants}
    for member, _ in fixed:
        participants_by_id.setdefault(member.id, member)
    for member in remainder_members:
        participants_by_id.setdefault(member.id, member)
    all_participants = list(participants_by_id.values())

    fixed_values: dict[UUID, Decimal] = {}
    try:
        for member, raw_value in fixed:
            value = Decimal(raw_value or "")
            if value < 0:
                raise ValueError("Fixed shares cannot be negative.")
            if analysis.fixed_share_unit == "CUSTOM_AMOUNT":
                paise = value * Decimal(100)
                if paise != paise.to_integral_value():
                    raise ValueError("Fixed amounts can have at most two decimal places.")
                value = paise
            fixed_values[member.id] = fixed_values.get(member.id, Decimal(0)) + value
    except (InvalidOperation, ValueError) as error:
        return None, [], [str(error) or "fixed_share_values"]

    if analysis.fixed_share_unit == "PERCENTAGE":
        fixed_total = sum(fixed_values.values(), Decimal(0))
        if fixed_total > Decimal(100):
            return None, [], ["fixed shares cannot exceed 100%"]
        remainder_value = Decimal(100) - fixed_total
        allocation_type = "PERCENTAGE"
    else:
        fixed_total = sum(fixed_values.values(), Decimal(0))
        if fixed_total > total_paise:
            return None, [], ["fixed shares cannot exceed the expense total"]
        remainder_value = Decimal(total_paise) - fixed_total
        allocation_type = "CUSTOM_AMOUNT"

    if not remainder_members and remainder_value > 0:
        return None, [], ["remainder_members"]

    allocations = dict(fixed_values)
    if remainder_members:
        if allocation_type == "CUSTOM_AMOUNT":
            base_share, remainder_paise = divmod(int(remainder_value), len(remainder_members))
            for index, member in enumerate(remainder_members):
                share = base_share + (1 if index < remainder_paise else 0)
                allocations[member.id] = allocations.get(member.id, Decimal(0)) + Decimal(share)
        else:
            per_member = remainder_value / Decimal(len(remainder_members))
            assigned = Decimal(0)
            for index, member in enumerate(remainder_members):
                share = remainder_value - assigned if index == len(remainder_members) - 1 else per_member
                allocations[member.id] = allocations.get(member.id, Decimal(0)) + share
                assigned += share

    if set(allocations) != set(participants_by_id):
        return None, [], ["participants need a split value"]
    ordered = [member.id for member in all_participants]
    values = [AllocationInput(member_id=member_id, value=allocations[member_id]) for member_id in ordered]
    return allocation_type, values, []


def _summary(
    data: dict[str, Any],
    members: list[GroupMember],
    missing: list[str],
    status: str,
    *,
    date_basis: str = "STATED",
) -> dict[str, Any]:
    names = {str(member.id): member.display_name for member in members}
    facts: list[dict[str, str]] = []
    if data.get("title"):
        facts.append({"label": "Expense", "value": str(data["title"]), "basis": "STATED"})
    if data.get("total_amount_paise") is not None:
        amount = Decimal(data["total_amount_paise"]) / Decimal(100)
        facts.append({"label": "Total", "value": f"₹{amount:.2f}", "basis": "STATED"})
    if data.get("expense_date"):
        display_date = date.fromisoformat(str(data["expense_date"])).strftime("%d %b %Y")
        facts.append({"label": "Date", "value": display_date, "basis": data.get("expense_date_basis", date_basis)})
    payer_names = [names[item] for item in data.get("payer_member_ids", []) if item in names]
    if payer_names:
        facts.append({"label": "Paid by", "value": ", ".join(payer_names), "basis": "STATED"})
    participant_names = [names[item] for item in data.get("participant_member_ids", []) if item in names]
    if participant_names:
        facts.append({"label": "Participants", "value": ", ".join(participant_names), "basis": "STATED"})
    split = data.get("split_rule")
    if isinstance(split, dict) and split.get("description"):
        fixed_parts = []
        for item in split.get("fixed_shares", []):
            member_name = names.get(item.get("member_id"))
            if member_name and item.get("value") is not None:
                suffix = "%" if split.get("fixed_share_unit") == "PERCENTAGE" else " rupees" if split.get("fixed_share_unit") == "CUSTOM_AMOUNT" else " (unit unclear)"
                fixed_parts.append(f"{member_name}: {item['value']}{suffix}")
        remainder_names = [names[item] for item in split.get("remainder_member_ids", []) if item in names]
        detail = "; ".join(fixed_parts)
        if remainder_names:
            detail += ("; " if detail else "") + "remainder equally among " + ", ".join(remainder_names)
        facts.append({
            "label": "Split",
            "value": detail or str(split["description"]),
            "basis": "CALCULATED" if data.get("allocation_values") else "STATED",
        })
    for item in data.get("allocation_values", []):
        if not isinstance(item, dict) or item.get("member_id") not in names:
            continue
        raw_value = Decimal(str(item.get("value", "0")))
        mode = data.get("allocation_type")
        shown = f"{raw_value.normalize()}%" if mode == "PERCENTAGE" else f"₹{raw_value / Decimal(100):.2f}" if mode == "CUSTOM_AMOUNT" else str(raw_value.normalize())
        facts.append({"label": f"Share · {names[item['member_id']]}", "value": shown, "basis": "CALCULATED"})
    return {"facts": facts, "missing_fields": missing, "draft_status": status}


def _clarification(data: dict[str, Any], missing: list[str], group: Group, members: list[GroupMember]) -> str:
    lines: list[str] = []
    if "title" in missing:
        lines.append("What was the expense for?")
    if "amount" in missing:
        lines.append("What was the total amount?")
    if "payer" in missing:
        lines.append("Who paid the bill? Please give the name of a group member.")
    if "date" in missing:
        lines.append(f"What was the expense date? It needs to be between {group.trip_start_date.isoformat()} and {group.trip_end_date.isoformat()}.")
    if "participants" in missing:
        names = ", ".join(member.display_name for member in members)
        lines.append(f"Who should share this expense? Name the members, or confirm it includes everyone in the group ({names}).")
    if any(field in missing for field in ("fixed_share_members", "fixed_share_values", "fixed_share_unit")):
        lines.append("For the fixed part, who gets it and what is their percentage or exact amount?")
    if "remainder_members" in missing:
        names_by_id = {str(member.id): member.display_name for member in members}
        rule = data.get("split_rule", {})
        fixed_names = [
            names_by_id[item["member_id"]]
            for item in rule.get("fixed_shares", [])
            if item.get("member_id") in names_by_id
        ] if isinstance(rule, dict) else []
        excluded = ", ".join(fixed_names) if fixed_names else "the fixed-share members"
        lines.append(f"Which members should split the remainder equally? I will exclude {excluded} unless you want them included.")
    if "split_rule" in missing:
        lines.append("How much of the expense is the fixed share, and which members should split the remainder equally?")
    if "split_values" in missing:
        mode = data.get("allocation_mode")
        if mode in {"PERCENTAGE", "CUSTOM_PERCENTAGE"}:
            lines.append("What percentage should each participant owe? The percentages must add up to 100%.")
        elif mode == "CUSTOM_AMOUNT":
            lines.append("What exact amount in rupees should each participant owe? The amounts must add up to the total.")
        else:
            lines.append("How should the expense be split among the participants?")
    if "payer_split_values" in missing:
        lines.append("How should the total contribution be divided between the selected payers?")
    if not lines:
        lines.append("Please correct any detail in the summary, or provide the missing member names.")
    facts: list[str] = []
    if data.get("title"):
        facts.append(str(data["title"]))
    if data.get("total_amount_paise") is not None:
        facts.append(f"₹{Decimal(data['total_amount_paise']) / Decimal(100):.2f}")
    if data.get("expense_date"):
        facts.append(str(data["expense_date"]))
    prefix = f"I understood this as: {', '.join(facts)}. " if facts else ""
    return prefix + "To prepare the expense proposal, please clarify:\n" + "\n".join(f"• {line}" for line in lines)


def _model_draft_context(data: dict[str, Any], members: list[GroupMember]) -> dict[str, Any]:
    names = {str(member.id): member.display_name for member in members}
    result = {
        key: value for key, value in data.items()
        if key not in {"payer_member_ids", "participant_member_ids", "allocation_values", "payer_allocation_values"}
    }
    result["payer_names"] = [names[item] for item in data.get("payer_member_ids", []) if item in names]
    result["participant_names"] = [names[item] for item in data.get("participant_member_ids", []) if item in names]
    split_rule = deepcopy(result.get("split_rule"))
    if isinstance(split_rule, dict):
        split_rule["fixed_shares"] = [
            {"member_name": names.get(item.get("member_id"), "unknown member"), "value": item.get("value")}
            for item in split_rule.get("fixed_shares", [])
        ]
        split_rule["remainder_member_names"] = [
            names[item] for item in split_rule.get("remainder_member_ids", []) if item in names
        ]
        result["split_rule"] = split_rule
    return result


def process_expense_message(
    db: Session,
    *,
    group_id: UUID,
    current_message_id: UUID,
    sender: GroupMember,
    text: str,
    expense_draft_id: UUID | None = None,
) -> tuple[str, str | None, UUID | None, dict[str, Any] | None]:
    group = db.scalar(
        select(Group).where(Group.id == group_id).options(selectinload(Group.members).selectinload(GroupMember.aliases))
    )
    if group is None:
        return "FAILED", "I couldn't load this group's details.", None, None
    active_members = [member for member in group.members if member.membership_status == "ACTIVE"]
    draft = None
    if expense_draft_id is not None:
        draft = db.scalar(select(ExpenseDraft).where(ExpenseDraft.id == expense_draft_id, ExpenseDraft.group_id == group_id))
        if draft is None or draft.status != COLLECTING:
            return "PROCESSED", "That expense clarification is no longer open. Start a new expense message if you want to record another expense.", None, None

    today = datetime.now(INDIA_TZ).date()
    existing_data = deepcopy(draft.draft_data) if draft is not None else {}
    context = {
        "today_in_India": today.isoformat(),
        "group_name": group.name,
        "currency": group.currency,
        "trip_start_date": group.trip_start_date.isoformat(),
        "trip_end_date": group.trip_end_date.isoformat(),
        "current_sender": sender.display_name,
        "active_members": [
            {"display_name": member.display_name, "aliases": [alias.alias for alias in member.aliases]}
            for member in active_members
        ],
        "expense_draft": _model_draft_context(existing_data, active_members) if draft is not None else None,
    }
    try:
        analysis = analyze_expense_message(text, context=context)
    except MessageAnalysisError:
        if draft is not None:
            return "FAILED", "I couldn't process this clarification right now. The expense draft is saved; please retry.", draft.id, draft.interpretation_summary
        return "FAILED", "I couldn't process that message right now. The message is saved; please try again later.", None, None

    if analysis.intent == "OTHER":
        if draft is None:
            return "PROCESSED", None, None, None
        return "PROCESSED", draft.last_question, draft.id, draft.interpretation_summary
    if analysis.intent == "EXISTING_EXPENSE_CHANGE":
        return "PROCESSED", "For an existing expense, use its edit or dispute controls in the conversation.", draft.id if draft else None, draft.interpretation_summary if draft else None
    if draft is None and analysis.intent == "UPDATE_DRAFT":
        return "PROCESSED", "There isn't an open expense draft to update. Describe the expense you want to add.", None, None

    member_map = member_name_map(active_members)
    data = existing_data
    missing: list[str] = []
    date_basis = "STATED"

    if analysis.title:
        data["title"] = analysis.title.strip()[:140]
    if analysis.amount_rupees:
        try:
            amount = Decimal(analysis.amount_rupees)
            paise = amount * Decimal(100)
            if amount.is_finite() and amount > 0 and paise == paise.to_integral_value():
                data["total_amount_paise"] = int(paise)
            else:
                missing.append("amount")
        except InvalidOperation:
            missing.append("amount")

    if analysis.expense_date:
        try:
            parsed_date = date.fromisoformat(analysis.expense_date)
            if group.trip_start_date <= parsed_date <= group.trip_end_date:
                data["expense_date"] = parsed_date.isoformat()
                data["expense_date_basis"] = "STATED"
            else:
                data.pop("expense_date", None)
                data.pop("expense_date_basis", None)
                missing.append("date")
        except ValueError:
            data.pop("expense_date", None)
            data.pop("expense_date_basis", None)
            missing.append("date")
    elif analysis.has_date_reference and analysis.expense_day_of_month is not None:
        resolved = _resolve_day(analysis.expense_day_of_month, group)
        if resolved:
            data["expense_date"] = resolved.isoformat()
            data["expense_date_basis"] = "INFERRED"
            date_basis = "INFERRED"
        else:
            data.pop("expense_date", None)
            data.pop("expense_date_basis", None)
            missing.append("date")
    elif not analysis.has_date_reference and "expense_date" not in data:
        if group.trip_start_date <= today <= group.trip_end_date:
            data["expense_date"] = today.isoformat()
            data["expense_date_basis"] = "INFERRED"
            date_basis = "INFERRED"
        else:
            missing.append("date")

    payers, unresolved_payers = resolve_member_names(analysis.payer_names, member_map, sender)
    if payers:
        data["payer_member_ids"] = [str(member.id) for member in payers]
    elif "payer_member_ids" not in data:
        missing.append("payer")
    if unresolved_payers:
        missing.append("payer")

    participants, unresolved_participants = resolve_member_names(analysis.participant_names, member_map, sender)
    fixed_entries, unresolved_fixed = _resolve_named_values(analysis.fixed_shares, member_map, sender)
    remainder_members: list[GroupMember] = []
    unresolved_remainder = False
    for name in analysis.remainder_member_names:
        member = sender if name.casefold() in {"current_sender", "me", "i"} else member_map.get(name.strip().casefold())
        if member is None:
            unresolved_remainder = True
        elif member.id not in {item.id for item in remainder_members}:
            remainder_members.append(member)

    if participants:
        data["participant_member_ids"] = [str(member.id) for member in participants]
    elif analysis.split_mode == "FIXED_PLUS_EQUAL_REMAINDER":
        combined = {member.id: member for member, _ in fixed_entries}
        combined.update({member.id: member for member in remainder_members})
        if combined:
            data["participant_member_ids"] = [str(member.id) for member in combined.values()]
    elif "participant_member_ids" not in data:
        missing.append("participants")
    if unresolved_participants:
        missing.append("participants")

    payer_ids = _id_list(data.get("payer_member_ids"))
    participant_ids = _id_list(data.get("participant_member_ids"))
    active_by_id = {member.id: member for member in active_members}
    participants = [active_by_id[item] for item in participant_ids if item in active_by_id]

    mode = analysis.split_mode or data.get("allocation_mode") or "EQUAL"
    total_paise = data.get("total_amount_paise")
    if mode == "FIXED_PLUS_EQUAL_REMAINDER":
        data["split_rule"] = {
            "type": mode,
            "description": "Fixed share plus equal remainder",
            "fixed_shares": [{"member_id": str(member.id), "value": value} for member, value in fixed_entries],
            "fixed_share_unit": analysis.fixed_share_unit,
            "remainder_member_ids": [str(member.id) for member in remainder_members],
        }
        if unresolved_fixed:
            missing.append("split_rule")
        elif not fixed_entries:
            missing.append("split_rule")
        if unresolved_remainder or not remainder_members:
            missing.append("remainder_members")
        if total_paise is None:
            missing.append("amount")
        if not unresolved_fixed and not unresolved_remainder and total_paise is not None:
            allocation_type, values, split_missing = _fixed_plus_remainder(
                analysis, participants, member_map, sender, int(total_paise)
            )
            for split_issue in split_missing:
                if split_issue in {"fixed_share_members", "fixed_share_values", "fixed_share_unit"}:
                    missing.append(split_issue)
                elif "fixed share" in split_issue:
                    missing.append("fixed_share_values")
                elif "participants" in split_issue:
                    missing.append("participants")
                elif "remainder" in split_issue:
                    missing.append("remainder_members")
                else:
                    missing.append("split_rule")
            if allocation_type and not split_missing:
                data["allocation_type"] = allocation_type
                data["allocation_mode"] = "CUSTOM_PERCENTAGE" if allocation_type == "PERCENTAGE" else "CUSTOM_AMOUNT"
                data["allocation_values"] = _store_allocations(values)
                data["split_rule"]["description"] = "Fixed share plus equal remainder"
    else:
        if mode not in {"EQUAL", "PERCENTAGE", "BY_SHARE", "CUSTOM_PERCENTAGE", "CUSTOM_SHARE", "CUSTOM_AMOUNT"}:
            missing.append("split_rule")
        else:
            data["allocation_mode"] = mode
            method = {"BY_SHARE": "WEIGHT", "CUSTOM_SHARE": "WEIGHT", "CUSTOM_PERCENTAGE": "PERCENTAGE"}.get(mode, mode)
            if method == "EQUAL":
                data["allocation_type"] = "EQUAL"
                data["allocation_values"] = []
                data["split_rule"] = {"type": "EQUAL", "description": "Equal shares"}
            elif participants and analysis.participant_names and all(item.value is not None for item in analysis.participant_names):
                try:
                    mapped_type, values = resolve_allocation_values(
                        analysis.participant_names,
                        participants,
                        mode,
                        amount_total_paise=int(total_paise or 0),
                    )
                    data["allocation_type"] = mapped_type
                    data["allocation_values"] = _store_allocations(values)
                    data["split_rule"] = {"type": mode, "description": f"{mode.replace('_', ' ').lower()} split"}
                except (ValueError, InvalidOperation):
                    missing.append("split_values")
            elif "allocation_values" not in data:
                missing.append("split_values")

    payer_mode = analysis.payer_split_mode or data.get("payer_allocation_mode") or "EQUAL"
    data["payer_allocation_mode"] = payer_mode
    if payer_mode == "EQUAL":
        data["payer_allocation_type"] = "EQUAL"
        data["payer_allocation_values"] = []
    elif len(payer_ids) > 1 and all(item.value is not None for item in analysis.payer_names):
        try:
            payer_type, payer_values = resolve_allocation_values(
                analysis.payer_names,
                [active_by_id[item] for item in payer_ids if item in active_by_id],
                payer_mode,
                amount_total_paise=int(total_paise or 0),
            )
            data["payer_allocation_type"] = payer_type
            data["payer_allocation_values"] = _store_allocations(payer_values)
        except (ValueError, InvalidOperation):
            missing.append("payer_split_values")
    elif len(payer_ids) > 1 and "payer_allocation_values" not in data:
        missing.append("payer_split_values")

    if not data.get("title"):
        missing.append("title")
    if total_paise is None:
        missing.append("amount")
    if not payer_ids:
        missing.append("payer")
    if not participant_ids:
        missing.append("participants")
    if not data.get("expense_date"):
        missing.append("date")
    missing = list(dict.fromkeys(missing))

    if draft is None:
        draft = ExpenseDraft(
            group_id=group_id,
            created_by_member_id=sender.id,
            source_message_id=current_message_id,
            status=COLLECTING,
            draft_data={},
            missing_fields=[],
        )
        db.add(draft)
        db.flush()
    draft.draft_data = data
    draft.missing_fields = missing
    draft.status = COLLECTING
    summary = _summary(data, active_members, missing, COLLECTING, date_basis=date_basis)
    draft.interpretation_summary = summary

    if missing:
        response = _clarification(data, missing, group, active_members)
        draft.last_question = response
        db.commit()
        return "PROCESSED", response, draft.id, summary

    db.commit()
    try:
        allocation_values = _read_allocations(data.get("allocation_values"))
        payer_values = _read_allocations(data.get("payer_allocation_values"))
        created = create_expense(
            db,
            group_id,
            ExpenseCreate(
                title=data["title"],
                total_amount_paise=int(data["total_amount_paise"]),
                payer_member_id=payer_ids[0],
                payer_member_ids=payer_ids,
                payer_allocation_type=data.get("payer_allocation_type", "EQUAL"),
                payer_allocation_mode=data.get("payer_allocation_mode", "EQUAL"),
                payer_allocation_values=payer_values,
                created_by_member_id=sender.id,
                participant_member_ids=participant_ids,
                expense_date=date.fromisoformat(data["expense_date"]),
                allocation_type=data.get("allocation_type", "EQUAL"),
                allocation_mode=data.get("allocation_mode", "EQUAL"),
                allocation_values=allocation_values,
            ),
        )
        draft = db.scalar(select(ExpenseDraft).where(ExpenseDraft.id == draft.id))
        draft.status = "SUBMITTED"
        draft.submitted_expense_id = created.id
        draft.missing_fields = []
        summary = _summary(data, active_members, [], "SUBMITTED", date_basis=date_basis)
        draft.interpretation_summary = summary
        db.commit()
        return "PROCESSED", f"Expense proposal created for {created.title}; waiting for the lead payer's approval.", draft.id, summary
    except (HTTPException, ValueError, InvalidOperation) as error:
        db.rollback()
        draft = db.scalar(select(ExpenseDraft).where(ExpenseDraft.id == draft.id))
        detail = error.detail if isinstance(error, HTTPException) else str(error)
        draft.last_question = f"I couldn't submit this proposal yet: {detail}"
        draft.status = COLLECTING
        summary = _summary(draft.draft_data, active_members, ["check_expense_details"], COLLECTING)
        draft.interpretation_summary = summary
        db.commit()
        return "PROCESSED", draft.last_question, draft.id, summary
    except Exception:
        db.rollback()
        logger.exception("Unexpected error while creating an expense from a saved draft.")
        logger_message = "I couldn't submit this proposal because of a server error. The draft is saved; please retry."
        draft = db.scalar(select(ExpenseDraft).where(ExpenseDraft.id == draft.id))
        draft.last_question = logger_message
        draft.status = COLLECTING
        db.commit()
        return "FAILED", logger_message, draft.id, draft.interpretation_summary
