"""Add expense disputes and preserve the last confirmed version."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_expense_disputes"
down_revision: Union[str, None] = "0004_expense_version_total_check"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("expenses", sa.Column("confirmed_version", sa.Integer(), nullable=True))
    op.execute(
        sa.text(
            "UPDATE expenses SET confirmed_version = current_version "
            "WHERE status = 'CONFIRMED'"
        )
    )

    op.create_table(
        "disputes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("expense_id", sa.Uuid(), nullable=False),
        sa.Column("raised_by_member_id", sa.Uuid(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["expense_id"], ["expenses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["raised_by_member_id"], ["group_members.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_disputes_expense_id", "disputes", ["expense_id"])
    op.create_index("ix_disputes_raised_by_member_id", "disputes", ["raised_by_member_id"])
    op.create_index("ix_disputes_status", "disputes", ["status"])


def downgrade() -> None:
    op.drop_index("ix_disputes_status", table_name="disputes")
    op.drop_index("ix_disputes_raised_by_member_id", table_name="disputes")
    op.drop_index("ix_disputes_expense_id", table_name="disputes")
    op.drop_table("disputes")
    op.drop_column("expenses", "confirmed_version")
