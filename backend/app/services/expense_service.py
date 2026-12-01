from datetime import datetime, timezone
from decimal import Decimal, ROUND_FLOOR
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Dispute,
    Expense,
    ExpenseAllocation,
    ExpensePayerAllocation,
    ExpenseApproval,
    ExpenseVersion,
    GroupMember,
)
from app.schemas.expenses import (
    ExpenseAllocationRead,
    ExpenseApprovalRead,
    ExpenseCreate,
    ExpenseDecision,
    DisputeCreate,
    DisputeRead,
    ExpenseRevision,
    ExpenseRead,
    ExpenseVersionRead,
    ExpensePayerAllocationRead,
    AllocationInput,
    DisputeManage,
    DisputeUpdate,
    ExpenseManage,
)
from app.services.group_service import get_group


def calculate_equal_shares(total_amount_paise: int, participant_ids: list[UUID]) -> list[int]:
    """Divide paise evenly; leftover paise go to participants in request order."""
    if total_amount_paise <= 0:
        raise HTTPException(status_code=422, detail="Expense amount must be greater than zero.")
    if not participant_ids or len(participant_ids) != len(set(participant_ids)):
        raise HTTPException(status_code=422, detail="Choose at least one unique participant.")

    base_share, remainder = divmod(total_amount_paise, len(participant_ids))
    return [base_share + (1 if index < remainder else 0) for index in range(len(participant_ids))]


def calculate_allocations(
    total_amount_paise: int,
    participant_ids: list[UUID],
    allocation_type: str,
    allocation_values: list[AllocationInput],
) -> list[tuple[int, str | None]]:
    """Return deterministic paise shares and their original inputs in participant order."""
    if total_amount_paise <= 0:
        raise HTTPException(status_code=422, detail="Expense amount must be greater than zero.")
    if not participant_ids or len(participant_ids) != len(set(participant_ids)):
        raise HTTPException(status_code=422, detail="Choose at least one unique participant.")
    if allocation_type == "EQUAL":
        if allocation_values:
            raise HTTPException(status_code=422, detail="Equal splits do not accept per-member split values.")
        return [(share, None) for share in calculate_equal_shares(total_amount_paise, participant_ids)]

    by_member: dict[UUID, Decimal] = {}
    for item in allocation_values:
        if item.member_id in by_member:
            raise HTTPException(status_code=422, detail="A split value can only be entered once per member.")
        by_member[item.member_id] = item.value
    if set(by_member) != set(participant_ids):
        raise HTTPException(status_code=422, detail="Enter a split value for every selected participant only.")

    values = [by_member[member_id] for member_id in participant_ids]
    if allocation_type == "CUSTOM_AMOUNT":
        if any(value != value.to_integral_value() for value in values):
            raise HTTPException(status_code=422, detail="Custom amounts must be entered in whole paise values.")
        shares = [int(value) for value in values]
        if sum(shares) != total_amount_paise:
            raise HTTPException(status_code=422, detail="Custom member amounts must add up exactly to the expense total.")
    else:
        if allocation_type == "PERCENTAGE" and sum(values, Decimal(0)) != Decimal(100):
            raise HTTPException(status_code=422, detail="Member percentages must add up to exactly 100%.")
        total_value = sum(values, Decimal(0))
        if total_value <= 0:
            raise HTTPException(status_code=422, detail="At least one member must have a positive split value.")
        exact_shares = [Decimal(total_amount_paise) * value / total_value for value in values]
        shares = [int(value.to_integral_value(rounding=ROUND_FLOOR)) for value in exact_shares]
        remaining_paise = total_amount_paise - sum(shares)
        remainder_order = sorted(
            range(len(values)),
            key=lambda index: (exact_shares[index] - Decimal(shares[index]), -index),
            reverse=True,
        )
        for index in remainder_order[:remaining_paise]:
            shares[index] += 1

    return [
        (share, format(value.normalize(), "f"))
        for share, value in zip(shares, values, strict=True)
    ]


def _add_allocations(
    db: Session,
    version: ExpenseVersion,
    participant_ids: list[UUID],
    allocations: list[tuple[int, str | None]],
    allocation_type: str,
) -> None:
    db.add_all(
        [
            ExpenseAllocation(
                expense_version_id=version.id,
                member_id=member_id,
                share_amount_paise=share,
                allocation_method=allocation_type,
                split_value=split_value,
                split_value_source="ORIGINAL" if split_value is not None else "NOT_NEEDED",
                position=index,
            )
            for index, (member_id, (share, split_value)) in enumerate(
                zip(participant_ids, allocations, strict=True)
            )
        ]
    )


def _add_payer_allocations(
    db: Session,
    version: ExpenseVersion,
    payer_ids: list[UUID],
    allocations: list[tuple[int, str | None]],
    allocation_type: str,
) -> None:
    db.add_all(
        [
            ExpensePayerAllocation(
                expense_version_id=version.id,
                member_id=member_id,
                amount_paise=amount,
                allocation_method=allocation_type,
                split_value=split_value,
                split_value_source="ORIGINAL" if split_value is not None else "NOT_NEEDED",
                position=index,
            )
            for index, (member_id, (amount, split_value)) in enumerate(
                zip(payer_ids, allocations, strict=True)
            )
        ]
    )


def _resolve_allocation_mode(mode: str | None, allocation_type: str) -> str:
    if mode is not None:
        compatible_types = {
            "EQUAL": {"EQUAL"},
            "PERCENTAGE": {"PERCENTAGE"},
            "BY_SHARE": {"WEIGHT"},
            "CUSTOM_PERCENTAGE": {"PERCENTAGE"},
            "CUSTOM_SHARE": {"WEIGHT"},
            "CUSTOM_AMOUNT": {"CUSTOM_AMOUNT"},
        }
        if allocation_type not in compatible_types.get(mode, set()):
            raise HTTPException(status_code=422, detail="The selected split way does not match its entered values.")
        return mode
    return {"EQUAL": "EQUAL", "WEIGHT": "BY_SHARE", "PERCENTAGE": "CUSTOM_PERCENTAGE", "CUSTOM_AMOUNT": "CUSTOM_AMOUNT"}[allocation_type]


def _expense_options():
    return (
        selectinload(Expense.payer),
        selectinload(Expense.versions).selectinload(ExpenseVersion.allocations).selectinload(ExpenseAllocation.member),
        selectinload(Expense.versions).selectinload(ExpenseVersion.payer_allocations).selectinload(ExpensePayerAllocation.member),
        selectinload(Expense.approvals).selectinload(ExpenseApproval.member),
        selectinload(Expense.disputes).selectinload(Dispute.raised_by),
    )


def _validate_version_payers(
    expense: Expense,
    version: ExpenseVersion,
    payer_ids: list[UUID],
    lead_payer_id: UUID,
) -> None:
    stored_payer_ids = [allocation.member_id for allocation in version.payer_allocations]
    if not stored_payer_ids:
        stored_payer_ids = [expense.payer_member_id]
    if set(payer_ids) != set(stored_payer_ids) or lead_payer_id != stored_payer_ids[0]:
        raise HTTPException(
            status_code=422,
            detail="Payer identities and the lead payer stay the same across expense versions; only contribution amounts can change.",
        )


def _to_read(expense: Expense) -> ExpenseRead:
    display_version_number = (
        expense.confirmed_version
        if expense.status in {"CONFIRMED", "DISPUTED", "VOIDED"} and expense.confirmed_version is not None
        else expense.current_version
    )
    version = next((item for item in expense.versions if item.version_number == display_version_number), None)
    if version is None:
        raise RuntimeError(f"Expense {expense.id} has no current version.")

    current_approvals = [
        item for item in expense.approvals if item.expense_version_id == version.id
    ]
    payer_approval = next(
        (
            item for item in current_approvals
            if item.member_id == expense.payer_member_id
            and item.approval_type in {"INITIAL_PAYER_APPROVAL", "CORRECTION_APPROVAL", "DISPUTE_APPROVAL"}
        ),
        None,
    )

    def allocations_for(item: ExpenseVersion) -> list[ExpenseAllocationRead]:
        return [
            ExpenseAllocationRead(
                member_id=allocation.member_id,
                member_name=allocation.member.display_name,
                share_amount_paise=allocation.share_amount_paise,
                allocation_method=allocation.allocation_method,
                split_value=allocation.split_value,
                split_value_source=allocation.split_value_source,
            )
            for allocation in item.allocations
        ]

    def payer_allocations_for(item: ExpenseVersion) -> list[ExpensePayerAllocationRead]:
        return [
            ExpensePayerAllocationRead(
                member_id=allocation.member_id,
                member_name=allocation.member.display_name,
                amount_paise=allocation.amount_paise,
                allocation_method=allocation.allocation_method,
                split_value=allocation.split_value,
                split_value_source=allocation.split_value_source,
            )
            for allocation in item.payer_allocations
        ]

    return ExpenseRead(
        id=expense.id,
        group_id=expense.group_id,
        title=version.title,
        total_amount_paise=version.total_amount_paise,
        currency=expense.currency,
        payer_member_id=expense.payer_member_id,
        payer_name=expense.payer.display_name,
        created_by_member_id=expense.created_by_member_id,
        expense_date=version.expense_date,
        allocation_type=version.allocation_type,
        allocation_mode=version.allocation_mode,
        payer_allocation_type=version.payer_allocation_type,
        payer_allocation_mode=version.payer_allocation_mode,
        status=expense.status,
        current_version=display_version_number,
        confirmed_version=expense.confirmed_version,
        created_at=expense.created_at,
        confirmed_at=expense.confirmed_at,
        approval_status=payer_approval.status if payer_approval else "MISSING",
        allocations=allocations_for(version),
        payer_allocations=payer_allocations_for(version),
        approvals=[
            ExpenseApprovalRead(
                member_id=item.member_id,
                member_name=item.member.display_name,
                approval_type=item.approval_type,
                status=item.status,
            )
            for item in current_approvals
        ],
        versions=[
            ExpenseVersionRead(
                version_number=item.version_number,
                title=item.title,
                total_amount_paise=item.total_amount_paise,
                expense_date=item.expense_date,
                allocation_type=item.allocation_type,
                allocation_mode=item.allocation_mode,
                payer_allocation_type=item.payer_allocation_type,
                payer_allocation_mode=item.payer_allocation_mode,
                change_reason=item.change_reason,
                is_dormant=item.is_dormant,
                created_at=item.created_at,
                allocations=allocations_for(item),
                payer_allocations=payer_allocations_for(item),
            )
            for item in expense.versions
        ],
        disputes=[
            DisputeRead(
                id=dispute.id,
                raised_by_member_id=dispute.raised_by_member_id,
                raised_by_name=dispute.raised_by.display_name,
                description=dispute.description,
                status=dispute.status,
                created_at=dispute.created_at,
                resolved_at=dispute.resolved_at,
            )
            for dispute in sorted(expense.disputes, key=lambda item: item.created_at, reverse=True)
        ],
    )


def _load_expense(db: Session, expense_id: UUID, *, lock: bool = False) -> Expense:
    statement = select(Expense).where(Expense.id == expense_id).options(*_expense_options())
    if lock:
        statement = statement.with_for_update()
    expense = db.scalar(statement)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    return expense


def list_group_expenses(db: Session, group_id: UUID) -> list[ExpenseRead]:
    get_group(db, group_id)
    statement = (
        select(Expense)
        .where(Expense.group_id == group_id)
        .options(*_expense_options())
        .order_by(Expense.created_at.desc())
    )
    return [_to_read(expense) for expense in db.scalars(statement).all()]


def create_expense(db: Session, group_id: UUID, payload: ExpenseCreate) -> ExpenseRead:
    group = get_group(db, group_id)
    if not group.trip_start_date <= payload.expense_date <= group.trip_end_date:
        raise HTTPException(status_code=422, detail="Expense date must fall within the trip dates.")

    participant_ids = payload.participant_member_ids
    if len(participant_ids) != len(set(participant_ids)):
        raise HTTPException(status_code=422, detail="A participant can only be selected once.")
    payer_ids = payload.payer_member_ids or [payload.payer_member_id]
    if not payer_ids or len(payer_ids) != len(set(payer_ids)):
        raise HTTPException(status_code=422, detail="Choose each payer once.")
    if payer_ids[0] != payload.payer_member_id:
        raise HTTPException(status_code=422, detail="The first selected payer must be the lead approver.")

    required_member_ids = set(participant_ids) | set(payer_ids) | {payload.payer_member_id, payload.created_by_member_id}
    members = db.scalars(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.id.in_(required_member_ids),
        )
    ).all()
    members_by_id = {member.id: member for member in members}
    if required_member_ids - members_by_id.keys():
        raise HTTPException(status_code=422, detail="Payers, creator, and participants must belong to this group.")
    if any(member.membership_status != "ACTIVE" for member in members):
        raise HTTPException(status_code=422, detail="Only active members can be included in an expense.")

    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Expense title cannot be blank.")

    allocations = calculate_allocations(
        payload.total_amount_paise,
        participant_ids,
        payload.allocation_type,
        payload.allocation_values,
    )
    payer_allocations = calculate_allocations(
        payload.total_amount_paise,
        payer_ids,
        payload.payer_allocation_type,
        payload.payer_allocation_values,
    )
    allocation_mode = _resolve_allocation_mode(payload.allocation_mode, payload.allocation_type)
    payer_allocation_mode = _resolve_allocation_mode(payload.payer_allocation_mode, payload.payer_allocation_type)
    expense = Expense(
        group_id=group_id,
        title=title,
        total_amount_paise=payload.total_amount_paise,
        currency=group.currency,
        payer_member_id=payload.payer_member_id,
        created_by_member_id=payload.created_by_member_id,
        expense_date=payload.expense_date,
        allocation_type=payload.allocation_type,
        status="PENDING_APPROVAL",
        current_version=1,
    )
    db.add(expense)
    db.flush()

    version = ExpenseVersion(
        expense_id=expense.id,
        version_number=1,
        title=title,
        total_amount_paise=payload.total_amount_paise,
        expense_date=payload.expense_date,
        allocation_type=payload.allocation_type,
        allocation_mode=allocation_mode,
        payer_allocation_type=payload.payer_allocation_type,
        payer_allocation_mode=payer_allocation_mode,
        change_reason="Initial proposal",
    )
    db.add(version)
    db.flush()

    _add_allocations(db, version, participant_ids, allocations, payload.allocation_type)
    _add_payer_allocations(db, version, payer_ids, payer_allocations, payload.payer_allocation_type)
    db.add(
        ExpenseApproval(
            expense_id=expense.id,
            expense_version_id=version.id,
            member_id=payload.payer_member_id,
            approval_type="INITIAL_PAYER_APPROVAL",
            status="PENDING",
        )
    )
    db.commit()
    return _to_read(_load_expense(db, expense.id))


def _restore_confirmed_version(expense: Expense) -> None:
    if expense.confirmed_version is None:
        raise HTTPException(status_code=409, detail="This expense has no confirmed version to restore.")
    version = next(
        (item for item in expense.versions if item.version_number == expense.confirmed_version),
        None,
    )
    if version is None:
        raise HTTPException(status_code=409, detail="The confirmed expense version could not be found.")
    expense.current_version = version.version_number
    expense.title = version.title
    expense.total_amount_paise = version.total_amount_paise
    expense.expense_date = version.expense_date
    expense.allocation_type = version.allocation_type


def raise_expense_dispute(db: Session, expense_id: UUID, payload: DisputeCreate) -> ExpenseRead:
    expense = _load_expense(db, expense_id, lock=True)
    if expense.status not in {"CONFIRMED", "DISPUTED"} or expense.confirmed_version is None:
        raise HTTPException(status_code=409, detail="Only confirmed expenses can be disputed.")

    member = db.scalar(
        select(GroupMember).where(
            GroupMember.id == payload.member_id,
            GroupMember.group_id == expense.group_id,
        )
    )
    if member is None or member.membership_status != "ACTIVE":
        raise HTTPException(status_code=403, detail="Only active members of this group can raise a dispute.")
    if member.id == expense.payer_member_id:
        raise HTTPException(status_code=403, detail="The payer cannot dispute an expense they already approved.")
    confirmed_version = next(
        (version for version in expense.versions if version.version_number == expense.confirmed_version),
        None,
    )
    if confirmed_version is None or member.id not in {allocation.member_id for allocation in confirmed_version.allocations}:
        raise HTTPException(status_code=403, detail="Only members included in this expense can raise a dispute.")
    description = payload.description.strip()
    if len(description) < 5:
        raise HTTPException(status_code=422, detail="Describe what you believe is wrong with this expense.")

    db.add(
        Dispute(
            expense_id=expense.id,
            raised_by_member_id=member.id,
            description=description,
            status="OPEN",
        )
    )
    expense.status = "DISPUTED"
    db.commit()
    return _to_read(_load_expense(db, expense.id))


def _make_pending_solution_dormant(expense: Expense) -> None:
    if expense.confirmed_version is None:
        raise HTTPException(status_code=409, detail="There is no confirmed version to restore.")
    pending_version = next(
        (version for version in expense.versions if version.version_number == expense.current_version),
        None,
    )
    if pending_version is None:
        raise HTTPException(status_code=409, detail="The pending solution version could not be found.")
    pending_version.is_dormant = True
    for approval in expense.approvals:
        if approval.expense_version_id == pending_version.id and approval.status in {"PENDING", "APPROVED"}:
            approval.status = "DORMANT"
    for dispute in expense.disputes:
        if dispute.status == "PENDING_APPROVAL":
            dispute.status = "OPEN"
    _restore_confirmed_version(expense)
    expense.status = "DISPUTED"


def edit_expense_dispute(
    db: Session,
    expense_id: UUID,
    dispute_id: UUID,
    payload: DisputeUpdate,
) -> ExpenseRead:
    expense = _load_expense(db, expense_id, lock=True)
    dispute = next(
        (item for item in expense.disputes if item.id == dispute_id and item.status in {"OPEN", "PENDING_APPROVAL"}),
        None,
    )
    if dispute is None:
        raise HTTPException(status_code=404, detail="Editable dispute not found.")
    if dispute.raised_by_member_id != payload.member_id:
        raise HTTPException(status_code=403, detail="Only the dispute author can edit it.")
    description = payload.description.strip()
    if len(description) < 5:
        raise HTTPException(status_code=422, detail="Describe what you believe is wrong with this expense.")
    if dispute.status == "PENDING_APPROVAL":
        _make_pending_solution_dormant(expense)
    dispute.description = description
    db.commit()
    return _to_read(_load_expense(db, expense.id))


def withdraw_expense_dispute(
    db: Session,
    expense_id: UUID,
    dispute_id: UUID,
    payload: DisputeManage,
) -> ExpenseRead:
    expense = _load_expense(db, expense_id, lock=True)
    dispute = next(
        (item for item in expense.disputes if item.id == dispute_id and item.status in {"OPEN", "PENDING_APPROVAL"}),
        None,
    )
    if dispute is None:
        raise HTTPException(status_code=404, detail="Removable dispute not found.")
    if dispute.raised_by_member_id != payload.member_id:
        raise HTTPException(status_code=403, detail="Only the dispute author can remove it.")
    if dispute.status == "PENDING_APPROVAL":
        _make_pending_solution_dormant(expense)
    dispute.status = "WITHDRAWN"
    dispute.resolved_at = datetime.now(timezone.utc)
    has_active_disputes = any(item.status in {"OPEN", "PENDING_APPROVAL"} for item in expense.disputes)
    expense.status = "DISPUTED" if has_active_disputes else "CONFIRMED"
    db.commit()
    return _to_read(_load_expense(db, expense.id))


def void_confirmed_expense(db: Session, expense_id: UUID, payload: ExpenseManage) -> ExpenseRead:
    expense = _load_expense(db, expense_id, lock=True)
    if expense.status != "CONFIRMED" or expense.confirmed_version is None:
        raise HTTPException(status_code=409, detail="Only confirmed expenses without an active dispute can be voided.")
    if payload.member_id != expense.payer_member_id:
        raise HTTPException(status_code=403, detail="Only the payer can void this expense.")
    expense.status = "VOIDED"
    db.commit()
    return _to_read(_load_expense(db, expense.id))


def revise_disputed_expense(
    db: Session,
    expense_id: UUID,
    dispute_id: UUID,
    payload: ExpenseRevision,
) -> ExpenseRead:
    expense = _load_expense(db, expense_id, lock=True)
    if expense.status != "DISPUTED" or expense.confirmed_version is None:
        raise HTTPException(status_code=409, detail="This expense has no open dispute to revise.")
    if payload.version_number != expense.current_version:
        raise HTTPException(status_code=409, detail="This correction is based on an outdated expense version.")
    dispute = next(
        (item for item in expense.disputes if item.id == dispute_id and item.status == "OPEN"),
        None,
    )
    if dispute is None:
        raise HTTPException(status_code=404, detail="Open dispute not found.")

    group = get_group(db, expense.group_id)
    if not group.trip_start_date <= payload.expense_date <= group.trip_end_date:
        raise HTTPException(status_code=422, detail="Expense date must fall within the trip dates.")
    participant_ids = payload.participant_member_ids
    if len(participant_ids) != len(set(participant_ids)):
        raise HTTPException(status_code=422, detail="A participant can only be selected once.")
    payer_ids = payload.payer_member_ids or [payload.payer_member_id]
    if not payer_ids or len(payer_ids) != len(set(payer_ids)) or payer_ids[0] != payload.payer_member_id:
        raise HTTPException(status_code=422, detail="The first selected payer must be the lead approver, with no duplicates.")
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Expense title cannot be blank.")

    confirmed_version = next(
        (version for version in expense.versions if version.version_number == expense.confirmed_version),
        None,
    )
    if confirmed_version is None:
        raise HTTPException(status_code=409, detail="The confirmed expense version could not be found.")
    _validate_version_payers(expense, confirmed_version, payer_ids, payload.payer_member_id)

    allocations = calculate_allocations(
        payload.total_amount_paise,
        participant_ids,
        payload.allocation_type,
        payload.allocation_values,
    )
    payer_allocations = calculate_allocations(
        payload.total_amount_paise,
        payer_ids,
        payload.payer_allocation_type,
        payload.payer_allocation_values,
    )
    allocation_mode = _resolve_allocation_mode(payload.allocation_mode, payload.allocation_type)
    payer_allocation_mode = _resolve_allocation_mode(payload.payer_allocation_mode, payload.payer_allocation_type)
    new_shares = dict(zip(participant_ids, (share for share, _ in allocations), strict=True))
    previous_shares = {
        allocation.member_id: allocation.share_amount_paise
        for allocation in confirmed_version.allocations
    }
    previous_payer_amounts = {
        allocation.member_id: allocation.amount_paise
        for allocation in confirmed_version.payer_allocations
    }
    if not previous_payer_amounts:
        previous_payer_amounts = {expense.payer_member_id: confirmed_version.total_amount_paise}
    new_payer_amounts = dict(zip(payer_ids, (amount for amount, _ in payer_allocations), strict=True))
    changed_member_ids = {
        member_id
        for member_id in previous_shares.keys() | new_shares.keys()
        if previous_shares.get(member_id, 0) != new_shares.get(member_id, 0)
    }
    changed_member_ids |= {
        member_id
        for member_id in previous_payer_amounts.keys() | new_payer_amounts.keys()
        if previous_payer_amounts.get(member_id, 0) != new_payer_amounts.get(member_id, 0)
    }
    approval_member_ids = changed_member_ids | {payload.payer_member_id}
    required_ids = approval_member_ids | set(participant_ids) | set(payer_ids) | {payload.member_id}
    member_records = db.scalars(
        select(GroupMember).where(
            GroupMember.group_id == expense.group_id,
            GroupMember.id.in_(required_ids),
        )
    ).all()
    members_by_id = {member.id: member for member in member_records}
    if required_ids - members_by_id.keys():
        raise HTTPException(status_code=422, detail="Participants and approvers must belong to this group.")
    if any(members_by_id[member_id].membership_status != "ACTIVE" for member_id in required_ids):
        raise HTTPException(status_code=422, detail="Only active members can participate in or approve a correction.")

    next_version_number = max(version.version_number for version in expense.versions) + 1
    version = ExpenseVersion(
        expense_id=expense.id,
        version_number=next_version_number,
        title=title,
        total_amount_paise=payload.total_amount_paise,
        expense_date=payload.expense_date,
        allocation_type=payload.allocation_type,
        allocation_mode=allocation_mode,
        payer_allocation_type=payload.payer_allocation_type,
        payer_allocation_mode=payer_allocation_mode,
        change_reason="Solution for disputes: " + "; ".join(
            item.description for item in expense.disputes if item.status == "OPEN"
        ),
    )
    db.add(version)
    db.flush()
    _add_allocations(db, version, participant_ids, allocations, payload.allocation_type)
    _add_payer_allocations(db, version, payer_ids, payer_allocations, payload.payer_allocation_type)
    db.add_all(
        [
            ExpenseApproval(
                expense_id=expense.id,
                expense_version_id=version.id,
                member_id=member_id,
                approval_type="DISPUTE_APPROVAL",
                status="PENDING",
            )
            for member_id in sorted(approval_member_ids, key=str)
        ]
    )
    expense.title = title
    expense.total_amount_paise = payload.total_amount_paise
    expense.expense_date = payload.expense_date
    expense.allocation_type = payload.allocation_type
    expense.payer_member_id = payload.payer_member_id
    expense.current_version = next_version_number
    expense.status = "PENDING_DISPUTE_APPROVAL"
    for open_dispute in expense.disputes:
        if open_dispute.status == "OPEN":
            open_dispute.status = "PENDING_APPROVAL"
    db.commit()
    return _to_read(_load_expense(db, expense.id))


def decide_expense(db: Session, expense_id: UUID, payload: ExpenseDecision, *, approve: bool) -> ExpenseRead:
    expense = _load_expense(db, expense_id, lock=True)
    if expense.status not in {
        "PENDING_APPROVAL",
        "PENDING_CORRECTION_APPROVAL",
        "PENDING_DISPUTE_APPROVAL",
    }:
        raise HTTPException(status_code=409, detail="This expense is no longer awaiting approval.")
    if payload.version_number != expense.current_version:
        raise HTTPException(status_code=409, detail="This approval refers to an outdated expense version.")

    current_version = next(
        version for version in expense.versions if version.version_number == expense.current_version
    )

    approval = next(
        (
            item for item in expense.approvals
            if item.expense_version_id == current_version.id
            and item.member_id == payload.member_id
        ),
        None,
    )
    if approval is None:
        raise HTTPException(status_code=403, detail="This member is not required to approve this expense version.")
    if approval.status != "PENDING":
        raise HTTPException(status_code=409, detail="This member has already responded to this expense version.")

    now = datetime.now(timezone.utc)
    approval.status = "APPROVED" if approve else "REJECTED"
    approval.comments = payload.comments
    approval.responded_at = now
    if not approve:
        if approval.approval_type == "DISPUTE_APPROVAL":
            disputes = [item for item in expense.disputes if item.status == "PENDING_APPROVAL"]
            if not disputes or expense.confirmed_version is None:
                raise HTTPException(status_code=409, detail="The disputed expense has no active confirmed version.")
            for dispute in disputes:
                dispute.status = "REJECTED"
                dispute.resolved_at = now
            _restore_confirmed_version(expense)
            expense.status = "CONFIRMED"
        else:
            expense.status = "REJECTED"
            expense.confirmed_at = None
    else:
        remaining = [
            item for item in expense.approvals
            if item.expense_version_id == current_version.id and item.status == "PENDING"
        ]
        if remaining:
            if approval.approval_type == "DISPUTE_APPROVAL":
                expense.status = "PENDING_DISPUTE_APPROVAL"
            elif approval.approval_type == "CORRECTION_APPROVAL":
                expense.status = "PENDING_CORRECTION_APPROVAL"
            else:
                expense.status = "PENDING_APPROVAL"
        else:
            expense.status = "CONFIRMED"
            expense.confirmed_at = now
            expense.confirmed_version = expense.current_version
            if approval.approval_type == "DISPUTE_APPROVAL":
                disputes = [item for item in expense.disputes if item.status == "PENDING_APPROVAL"]
                if not disputes:
                    raise HTTPException(status_code=409, detail="The disputed expense has no active dispute.")
                for dispute in disputes:
                    dispute.status = "RESOLVED"
                    dispute.resolved_at = now
    db.commit()
    return _to_read(_load_expense(db, expense_id))


def revise_expense(db: Session, expense_id: UUID, payload: ExpenseRevision) -> ExpenseRead:
    expense = _load_expense(db, expense_id, lock=True)
    if expense.status not in {"REJECTED", "PENDING_APPROVAL"}:
        raise HTTPException(status_code=409, detail="This expense cannot be edited in its current status.")
    editing_before_initial_approval = expense.status == "PENDING_APPROVAL"
    if payload.version_number != expense.current_version:
        raise HTTPException(status_code=409, detail="This correction is based on an outdated expense version.")
    if payload.member_id != expense.payer_member_id:
        raise HTTPException(status_code=403, detail="Only the payer can edit this expense proposal.")

    group = get_group(db, expense.group_id)
    if not group.trip_start_date <= payload.expense_date <= group.trip_end_date:
        raise HTTPException(status_code=422, detail="Expense date must fall within the trip dates.")
    participant_ids = payload.participant_member_ids
    if len(participant_ids) != len(set(participant_ids)):
        raise HTTPException(status_code=422, detail="A participant can only be selected once.")
    payer_ids = payload.payer_member_ids or [payload.payer_member_id]
    if not payer_ids or len(payer_ids) != len(set(payer_ids)) or payer_ids[0] != payload.payer_member_id:
        raise HTTPException(status_code=422, detail="The first selected payer must be the lead approver, with no duplicates.")
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Expense title cannot be blank.")

    previous_version = next(
        version for version in expense.versions if version.version_number == expense.current_version
    )
    _validate_version_payers(expense, previous_version, payer_ids, payload.payer_member_id)
    previous_shares = {allocation.member_id: allocation.share_amount_paise for allocation in previous_version.allocations}
    allocations = calculate_allocations(
        payload.total_amount_paise,
        participant_ids,
        payload.allocation_type,
        payload.allocation_values,
    )
    payer_allocations = calculate_allocations(
        payload.total_amount_paise,
        payer_ids,
        payload.payer_allocation_type,
        payload.payer_allocation_values,
    )
    allocation_mode = _resolve_allocation_mode(payload.allocation_mode, payload.allocation_type)
    payer_allocation_mode = _resolve_allocation_mode(payload.payer_allocation_mode, payload.payer_allocation_type)
    new_shares = dict(zip(participant_ids, (share for share, _ in allocations), strict=True))
    changed_member_ids = {
        member_id
        for member_id in previous_shares.keys() | new_shares.keys()
        if previous_shares.get(member_id, 0) != new_shares.get(member_id, 0)
    }
    previous_payer_amounts = {
        allocation.member_id: allocation.amount_paise
        for allocation in previous_version.payer_allocations
    }
    if not previous_payer_amounts:
        previous_payer_amounts = {expense.payer_member_id: previous_version.total_amount_paise}
    new_payer_amounts = dict(zip(payer_ids, (amount for amount, _ in payer_allocations), strict=True))
    changed_member_ids |= {
        member_id
        for member_id in previous_payer_amounts.keys() | new_payer_amounts.keys()
        if previous_payer_amounts.get(member_id, 0) != new_payer_amounts.get(member_id, 0)
    }

    approval_member_ids = {payload.payer_member_id} if editing_before_initial_approval else changed_member_ids | {payload.payer_member_id}
    member_records = db.scalars(
        select(GroupMember).where(
            GroupMember.group_id == expense.group_id,
            GroupMember.id.in_(approval_member_ids | set(participant_ids) | set(payer_ids)),
        )
    ).all()
    members_by_id = {member.id: member for member in member_records}
    required_ids = approval_member_ids | set(participant_ids) | set(payer_ids)
    if required_ids - members_by_id.keys():
        raise HTTPException(status_code=422, detail="Participants and approvers must belong to this group.")
    if any(members_by_id[member_id].membership_status != "ACTIVE" for member_id in required_ids):
        raise HTTPException(status_code=422, detail="Only active members can participate in or approve a correction.")

    next_version_number = max(version.version_number for version in expense.versions) + 1
    version = ExpenseVersion(
        expense_id=expense.id,
        version_number=next_version_number,
        title=title,
        total_amount_paise=payload.total_amount_paise,
        expense_date=payload.expense_date,
        allocation_type=payload.allocation_type,
        allocation_mode=allocation_mode,
        payer_allocation_type=payload.payer_allocation_type,
        payer_allocation_mode=payer_allocation_mode,
        change_reason=(
            "Payer edit before initial approval"
            if editing_before_initial_approval
            else "Payer correction after rejection"
        ),
    )
    db.add(version)
    db.flush()
    _add_allocations(db, version, participant_ids, allocations, payload.allocation_type)
    _add_payer_allocations(db, version, payer_ids, payer_allocations, payload.payer_allocation_type)
    approval_type = "INITIAL_PAYER_APPROVAL" if editing_before_initial_approval else "CORRECTION_APPROVAL"
    if editing_before_initial_approval:
        for existing_approval in expense.approvals:
            if existing_approval.expense_version_id == previous_version.id and existing_approval.status == "PENDING":
                existing_approval.status = "SUPERSEDED"
    db.add_all(
        [
            ExpenseApproval(
                expense_id=expense.id,
                expense_version_id=version.id,
                member_id=member_id,
                approval_type=approval_type,
                status="PENDING",
            )
            for member_id in sorted(approval_member_ids, key=str)
        ]
    )

    expense.title = title
    expense.total_amount_paise = payload.total_amount_paise
    expense.expense_date = payload.expense_date
    expense.allocation_type = payload.allocation_type
    expense.payer_member_id = payload.payer_member_id
    expense.current_version = next_version_number
    expense.status = (
        "PENDING_APPROVAL"
        if editing_before_initial_approval or not changed_member_ids - {payload.payer_member_id}
        else "PENDING_CORRECTION_APPROVAL"
    )
    expense.confirmed_at = None
    db.commit()
    return _to_read(_load_expense(db, expense.id))
