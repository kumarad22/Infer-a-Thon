"""Store versioned payer contributions for multi-payer expenses."""

from typing import Sequence, Union
from uuid import uuid4

from alembic import op
import sqlalchemy as sa


revision: str = "0007_expense_multi_payers"
down_revision: Union[str, None] = "0006_split_inputs_dormant"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "expense_versions",
        sa.Column("payer_allocation_type", sa.String(length=24), nullable=False, server_default="EQUAL"),
    )
    op.alter_column("expense_versions", "payer_allocation_type", server_default=None)
    op.create_table(
        "expense_payer_allocations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("expense_version_id", sa.Uuid(), nullable=False),
        sa.Column("member_id", sa.Uuid(), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("allocation_method", sa.String(length=24), nullable=False),
        sa.Column("split_value", sa.String(length=32), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.CheckConstraint("amount_paise >= 0", name="ck_expense_payer_allocations_nonnegative_amount"),
        sa.ForeignKeyConstraint(["expense_version_id"], ["expense_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["member_id"], ["group_members.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("expense_version_id", "member_id", name="uq_expense_payer_allocation_member"),
    )
    op.create_index("ix_expense_payer_allocations_expense_version_id", "expense_payer_allocations", ["expense_version_id"])
    op.create_index("ix_expense_payer_allocations_member_id", "expense_payer_allocations", ["member_id"])

    connection = op.get_bind()
    rows = connection.execute(
        sa.text(
            "SELECT version.id AS version_id, expense.payer_member_id AS member_id, "
            "version.total_amount_paise AS amount_paise "
            "FROM expense_versions AS version "
            "JOIN expenses AS expense ON expense.id = version.expense_id"
        )
    ).mappings()
    payer_allocations = sa.table(
        "expense_payer_allocations",
        sa.column("id", sa.Uuid()),
        sa.column("expense_version_id", sa.Uuid()),
        sa.column("member_id", sa.Uuid()),
        sa.column("amount_paise", sa.Integer()),
        sa.column("allocation_method", sa.String()),
        sa.column("split_value", sa.String()),
        sa.column("position", sa.Integer()),
    )
    for row in rows:
        connection.execute(
            payer_allocations.insert().values(
                id=uuid4(),
                expense_version_id=row["version_id"],
                member_id=row["member_id"],
                amount_paise=row["amount_paise"],
                allocation_method="EQUAL",
                split_value=None,
                position=0,
            )
        )


def downgrade() -> None:
    op.drop_index("ix_expense_payer_allocations_member_id", table_name="expense_payer_allocations")
    op.drop_index("ix_expense_payer_allocations_expense_version_id", table_name="expense_payer_allocations")
    op.drop_table("expense_payer_allocations")
    op.drop_column("expense_versions", "payer_allocation_type")
