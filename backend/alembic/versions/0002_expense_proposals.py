"""Add expenses, allocations, versions, and payer approvals."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_expense_proposals"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "expenses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("total_amount_paise", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("payer_member_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_member_id", sa.Uuid(), nullable=False),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("allocation_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("current_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("total_amount_paise > 0", name="ck_expenses_positive_total"),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["payer_member_id"], ["group_members.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_member_id"], ["group_members.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_expenses_group_id", "expenses", ["group_id"])
    op.create_index("ix_expenses_payer_member_id", "expenses", ["payer_member_id"])
    op.create_index("ix_expenses_created_by_member_id", "expenses", ["created_by_member_id"])
    op.create_index("ix_expenses_status", "expenses", ["status"])

    op.create_table(
        "expense_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("expense_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["expense_id"], ["expenses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("expense_id", "version_number", name="uq_expense_version_number"),
    )
    op.create_index("ix_expense_versions_expense_id", "expense_versions", ["expense_id"])

    op.create_table(
        "expense_allocations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("expense_version_id", sa.Uuid(), nullable=False),
        sa.Column("member_id", sa.Uuid(), nullable=False),
        sa.Column("share_amount_paise", sa.Integer(), nullable=False),
        sa.Column("allocation_method", sa.String(length=24), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.CheckConstraint("share_amount_paise >= 0", name="ck_expense_allocations_nonnegative_share"),
        sa.ForeignKeyConstraint(["expense_version_id"], ["expense_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["member_id"], ["group_members.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_expense_allocations_expense_version_id", "expense_allocations", ["expense_version_id"])
    op.create_index("ix_expense_allocations_member_id", "expense_allocations", ["member_id"])

    op.create_table(
        "approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("expense_id", sa.Uuid(), nullable=False),
        sa.Column("expense_version_id", sa.Uuid(), nullable=False),
        sa.Column("member_id", sa.Uuid(), nullable=False),
        sa.Column("approval_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["expense_id"], ["expenses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["expense_version_id"], ["expense_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["member_id"], ["group_members.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "expense_id",
            "expense_version_id",
            "member_id",
            "approval_type",
            name="uq_expense_approval_per_version",
        ),
    )
    op.create_index("ix_approvals_expense_id", "approvals", ["expense_id"])
    op.create_index("ix_approvals_expense_version_id", "approvals", ["expense_version_id"])
    op.create_index("ix_approvals_member_id", "approvals", ["member_id"])


def downgrade() -> None:
    op.drop_index("ix_approvals_member_id", table_name="approvals")
    op.drop_index("ix_approvals_expense_version_id", table_name="approvals")
    op.drop_index("ix_approvals_expense_id", table_name="approvals")
    op.drop_table("approvals")
    op.drop_index("ix_expense_allocations_member_id", table_name="expense_allocations")
    op.drop_index("ix_expense_allocations_expense_version_id", table_name="expense_allocations")
    op.drop_table("expense_allocations")
    op.drop_index("ix_expense_versions_expense_id", table_name="expense_versions")
    op.drop_table("expense_versions")
    op.drop_index("ix_expenses_status", table_name="expenses")
    op.drop_index("ix_expenses_created_by_member_id", table_name="expenses")
    op.drop_index("ix_expenses_payer_member_id", table_name="expenses")
    op.drop_index("ix_expenses_group_id", table_name="expenses")
    op.drop_table("expenses")
