from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.expenses import ExpenseCreate, ExpenseDecision, ExpenseRead
from app.services.expense_service import create_expense, decide_expense, list_group_expenses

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
