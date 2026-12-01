"""Store the proposal fields on each expense version."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_expense_version_snapshots"
down_revision: Union[str, None] = "0002_expense_proposals"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("expense_versions", sa.Column("title", sa.String(length=140), nullable=True))
    op.add_column("expense_versions", sa.Column("total_amount_paise", sa.Integer(), nullable=True))
    op.add_column("expense_versions", sa.Column("expense_date", sa.Date(), nullable=True))
    op.add_column("expense_versions", sa.Column("allocation_type", sa.String(length=24), nullable=True))

    op.execute(
        sa.text(
            "UPDATE expense_versions AS version "
            "SET title = expense.title, "
            "total_amount_paise = expense.total_amount_paise, "
            "expense_date = expense.expense_date, "
            "allocation_type = expense.allocation_type "
            "FROM expenses AS expense "
            "WHERE version.expense_id = expense.id"
        )
    )

    op.alter_column("expense_versions", "title", nullable=False)
    op.alter_column("expense_versions", "total_amount_paise", nullable=False)
    op.alter_column("expense_versions", "expense_date", nullable=False)
    op.alter_column("expense_versions", "allocation_type", nullable=False)


def downgrade() -> None:
    op.drop_column("expense_versions", "allocation_type")
    op.drop_column("expense_versions", "expense_date")
    op.drop_column("expense_versions", "total_amount_paise")
    op.drop_column("expense_versions", "title")
