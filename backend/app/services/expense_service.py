from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Expense,
    ExpenseAllocation,
    ExpenseApproval,
    ExpenseVersion,
    GroupMember,
)
from app.schemas.expenses import (
    ExpenseAllocationRead,
    ExpenseCreate,
    ExpenseDecision,
    ExpenseRead,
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


def _expense_options():
    return (
        selectinload(Expense.payer),
        selectinload(Expense.versions).selectinload(ExpenseVersion.allocations).selectinload(ExpenseAllocation.member),
        selectinload(Expense.approvals),
    )


def _to_read(expense: Expense) -> ExpenseRead:
    version = next((item for item in expense.versions if item.version_number == expense.current_version), None)
    if version is None:
        raise RuntimeError(f"Expense {expense.id} has no current version.")

    approval = next(
        (
            item for item in expense.approvals
            if item.expense_version_id == version.id
            and item.approval_type == "INITIAL_PAYER_APPROVAL"
            and item.member_id == expense.payer_member_id
        ),
        None,
    )

    return ExpenseRead(
        id=expense.id,
        group_id=expense.group_id,
        title=expense.title,
        total_amount_paise=expense.total_amount_paise,
        currency=expense.currency,
        payer_member_id=expense.payer_member_id,
        payer_name=expense.payer.display_name,
        created_by_member_id=expense.created_by_member_id,
        expense_date=expense.expense_date,
        allocation_type=expense.allocation_type,
        status=expense.status,
        current_version=expense.current_version,
        created_at=expense.created_at,
        confirmed_at=expense.confirmed_at,
        approval_status=approval.status if approval else "MISSING",
        allocations=[
            ExpenseAllocationRead(
                member_id=allocation.member_id,
                member_name=allocation.member.display_name,
                share_amount_paise=allocation.share_amount_paise,
                allocation_method=allocation.allocation_method,
            )
            for allocation in version.allocations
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

    required_member_ids = set(participant_ids) | {payload.payer_member_id, payload.created_by_member_id}
    members = db.scalars(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.id.in_(required_member_ids),
        )
    ).all()
    members_by_id = {member.id: member for member in members}
    if required_member_ids - members_by_id.keys():
        raise HTTPException(status_code=422, detail="Payer, creator, and participants must belong to this group.")
    if any(member.membership_status != "ACTIVE" for member in members):
        raise HTTPException(status_code=422, detail="Only active members can be included in an expense.")

    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Expense title cannot be blank.")

    shares = calculate_equal_shares(payload.total_amount_paise, participant_ids)
    expense = Expense(
        group_id=group_id,
        title=title,
        total_amount_paise=payload.total_amount_paise,
        currency=group.currency,
        payer_member_id=payload.payer_member_id,
        created_by_member_id=payload.created_by_member_id,
        expense_date=payload.expense_date,
        allocation_type="EQUAL",
        status="PENDING_APPROVAL",
        current_version=1,
    )
    db.add(expense)
    db.flush()

    version = ExpenseVersion(expense_id=expense.id, version_number=1, change_reason="Initial proposal")
    db.add(version)
    db.flush()

    db.add_all(
        [
            ExpenseAllocation(
                expense_version_id=version.id,
                member_id=member_id,
                share_amount_paise=share,
                allocation_method="EQUAL",
                position=index,
            )
            for index, (member_id, share) in enumerate(zip(participant_ids, shares, strict=True))
        ]
    )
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


def decide_expense(db: Session, expense_id: UUID, payload: ExpenseDecision, *, approve: bool) -> ExpenseRead:
    expense = _load_expense(db, expense_id, lock=True)
    if expense.status != "PENDING_APPROVAL":
        raise HTTPException(status_code=409, detail="This expense is no longer awaiting approval.")
    if payload.version_number != expense.current_version:
        raise HTTPException(status_code=409, detail="This approval refers to an outdated expense version.")
    if payload.member_id != expense.payer_member_id:
        raise HTTPException(status_code=403, detail="Only the payer can approve or reject this proposal.")

    approval = next(
        (
            item for item in expense.approvals
            if item.expense_version_id == next(
                version.id for version in expense.versions if version.version_number == expense.current_version
            )
            and item.member_id == payload.member_id
            and item.approval_type == "INITIAL_PAYER_APPROVAL"
        ),
        None,
    )
    if approval is None or approval.status != "PENDING":
        raise HTTPException(status_code=409, detail="No pending payer approval exists for this version.")

    now = datetime.now(timezone.utc)
    approval.status = "APPROVED" if approve else "REJECTED"
    approval.comments = payload.comments
    approval.responded_at = now
    expense.status = "CONFIRMED" if approve else "REJECTED"
    expense.confirmed_at = now if approve else None
    db.commit()
    return _to_read(_load_expense(db, expense_id))
