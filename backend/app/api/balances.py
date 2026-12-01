from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.balances import GroupBalanceRead
from app.services.balance_service import get_group_balances


router = APIRouter(tags=["balances"])


@router.get("/groups/{group_id}/balances", response_model=GroupBalanceRead)
def get_balances(group_id: UUID, db: Session = Depends(get_db)) -> GroupBalanceRead:
    return get_group_balances(db, group_id)
