from functools import lru_cache
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Expense, ExpenseVersion
from app.schemas.balances import GroupBalanceRead, MemberBalanceRead, SuggestedTransferRead
from app.services.group_service import get_group


def _minimum_transfer_indices(balances: tuple[int, ...]) -> tuple[tuple[int, int, int], ...]:
    """Find an exact minimum-count settlement plan for integer paise balances."""

    @lru_cache(maxsize=None)
    def solve(state: tuple[int, ...]) -> tuple[tuple[int, int, int], ...]:
        try:
            first_index = next(index for index, balance in enumerate(state) if balance != 0)
        except StopIteration:
            return ()

        first_balance = state[first_index]
        non_zero_count = sum(balance != 0 for balance in state)
        best_plan: tuple[tuple[int, int, int], ...] | None = None
        seen_counterparty_balances: set[int] = set()
        for counterparty_index in range(first_index + 1, len(state)):
            counterparty_balance = state[counterparty_index]
            if first_balance * counterparty_balance >= 0 or counterparty_balance in seen_counterparty_balances:
                continue
            seen_counterparty_balances.add(counterparty_balance)
            amount = min(abs(first_balance), abs(counterparty_balance))
            next_state = list(state)
            next_state[first_index] += amount if first_balance < 0 else -amount
            next_state[counterparty_index] += amount if counterparty_balance < 0 else -amount
            remainder = solve(tuple(next_state))
            debtor_index, creditor_index = (
                (first_index, counterparty_index) if first_balance < 0 else (counterparty_index, first_index)
            )
            candidate = ((debtor_index, creditor_index, amount),) + remainder
            if best_plan is None or len(candidate) < len(best_plan):
                best_plan = candidate
            if len(best_plan) == (non_zero_count + 1) // 2:
                break
            if amount == abs(first_balance) == abs(counterparty_balance):
                break
        if best_plan is None:
            # A valid balance set sums to zero; reaching here means the ledger is inconsistent.
            raise ValueError("Cannot settle a non-zero-sum balance set.")
        return best_plan

    if sum(balances) != 0:
        raise ValueError("Group expense balances must sum to zero.")
    return solve(balances)


def get_group_balances(db: Session, group_id: UUID) -> GroupBalanceRead:
    group = get_group(db, group_id)
    members = sorted(group.members, key=lambda member: str(member.id))
    member_index = {member.id: index for index, member in enumerate(members)}
    balances = [0] * len(members)
    statement = (
        select(Expense)
        .where(
            Expense.group_id == group_id,
            Expense.status.in_(["CONFIRMED", "DISPUTED", "PENDING_DISPUTE_APPROVAL"]),
        )
        .options(
            selectinload(Expense.versions).selectinload(ExpenseVersion.allocations),
            selectinload(Expense.versions).selectinload(ExpenseVersion.payer_allocations),
        )
    )
    expenses = db.scalars(statement).all()
    for expense in expenses:
        version_number = expense.confirmed_version
        if version_number is None and expense.status == "CONFIRMED":
            version_number = expense.current_version
        version = next((item for item in expense.versions if item.version_number == version_number), None)
        if version is None:
            raise HTTPException(status_code=409, detail=f"Expense {expense.id} is missing its confirmed version.")
        if version.payer_allocations:
            for payment in version.payer_allocations:
                payer_index = member_index.get(payment.member_id)
                if payer_index is not None:
                    balances[payer_index] += payment.amount_paise
        else:
            payer_index = member_index.get(expense.payer_member_id)
            if payer_index is not None:
                balances[payer_index] += version.total_amount_paise
        for allocation in version.allocations:
            index = member_index.get(allocation.member_id)
            if index is not None:
                balances[index] -= allocation.share_amount_paise

    try:
        transfers = _minimum_transfer_indices(tuple(balances))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    return GroupBalanceRead(
        group_id=group.id,
        currency=group.currency,
        members=[
            MemberBalanceRead(
                member_id=member.id,
                member_name=member.display_name,
                net_balance_paise=balances[index],
            )
            for index, member in enumerate(members)
        ],
        suggested_transfers=[
            SuggestedTransferRead(
                from_member_id=members[from_index].id,
                from_member_name=members[from_index].display_name,
                to_member_id=members[to_index].id,
                to_member_name=members[to_index].display_name,
                amount_paise=amount,
            )
            for from_index, to_index, amount in transfers
        ],
    )
