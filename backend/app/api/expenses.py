from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.expenses import (
    DisputeCreate,
    DisputeManage,
    DisputeUpdate,
    ExpenseCreate,
    ExpenseDecision,
    ExpenseManage,
    ExpenseRead,
    ExpenseRevision,
)
from app.services.expense_service import (
    create_expense,
    decide_expense,
    edit_expense_dispute,
    list_group_expenses,
    raise_expense_dispute,
    revise_disputed_expense,
    revise_expense,
    void_confirmed_expense,
    withdraw_expense_dispute,
)

router = APIRouter(tags=["expenses"])


@router.get("/groups/{group_id}/expenses", response_model=list[ExpenseRead])
def get_group_expenses(group_id: UUID, db: Session = Depends(get_db)) -> list[ExpenseRead]:
    return list_group_expenses(db, group_id)


@router.post(
    "/groups/{group_id}/expenses",
    response_model=ExpenseRead,
    status_code=status.HTTP_201_CREATED,
)
def post_group_expense(
    group_id: UUID,
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return create_expense(db, group_id, payload)


@router.post("/expenses/{expense_id}/approve", response_model=ExpenseRead)
def approve_expense(
    expense_id: UUID,
    payload: ExpenseDecision,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return decide_expense(db, expense_id, payload, approve=True)


@router.post("/expenses/{expense_id}/reject", response_model=ExpenseRead)
def reject_expense(
    expense_id: UUID,
    payload: ExpenseDecision,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return decide_expense(db, expense_id, payload, approve=False)


@router.post("/expenses/{expense_id}/void", response_model=ExpenseRead)
def post_void_expense(
    expense_id: UUID,
    payload: ExpenseManage,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return void_confirmed_expense(db, expense_id, payload)


@router.put("/expenses/{expense_id}/revise", response_model=ExpenseRead)
def revise_expense_proposal(
    expense_id: UUID,
    payload: ExpenseRevision,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return revise_expense(db, expense_id, payload)


@router.post("/expenses/{expense_id}/disputes", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def create_expense_dispute(
    expense_id: UUID,
    payload: DisputeCreate,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return raise_expense_dispute(db, expense_id, payload)


@router.patch(
    "/expenses/{expense_id}/disputes/{dispute_id}",
    response_model=ExpenseRead,
)
def patch_expense_dispute(
    expense_id: UUID,
    dispute_id: UUID,
    payload: DisputeUpdate,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return edit_expense_dispute(db, expense_id, dispute_id, payload)


@router.delete(
    "/expenses/{expense_id}/disputes/{dispute_id}",
    response_model=ExpenseRead,
)
def delete_expense_dispute(
    expense_id: UUID,
    dispute_id: UUID,
    payload: DisputeManage,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return withdraw_expense_dispute(db, expense_id, dispute_id, payload)


@router.put(
    "/expenses/{expense_id}/disputes/{dispute_id}/revise",
    response_model=ExpenseRead,
)
def revise_dispute_proposal(
    expense_id: UUID,
    dispute_id: UUID,
    payload: ExpenseRevision,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    return revise_disputed_expense(db, expense_id, dispute_id, payload)
