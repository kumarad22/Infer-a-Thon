"""Preserve split modes and recover version totals from saved allocations."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008_exact_split_history"
down_revision: Union[str, None] = "0007_expense_multi_payers"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The original snapshot migration copied the latest total and method into
    # every version. The version-specific final shares let us restore both.
    op.execute(
        sa.text(
            "UPDATE expense_versions AS version "
            "SET total_amount_paise = saved.total_amount_paise, "
            "allocation_type = saved.allocation_method "
            "FROM (SELECT expense_version_id, SUM(share_amount_paise)::integer AS total_amount_paise, "
            "MIN(allocation_method) AS allocation_method "
            "FROM expense_allocations GROUP BY expense_version_id) AS saved "
            "WHERE version.id = saved.expense_version_id"
        )
    )

    op.add_column(
        "expense_versions",
        sa.Column("allocation_mode", sa.String(length=28), nullable=False, server_default="EQUAL"),
    )
    op.execute(
        sa.text(
            "UPDATE expense_versions SET allocation_mode = CASE allocation_type "
            "WHEN 'WEIGHT' THEN 'BY_SHARE' "
            "WHEN 'PERCENTAGE' THEN 'CUSTOM_PERCENTAGE' "
            "WHEN 'CUSTOM_AMOUNT' THEN 'CUSTOM_AMOUNT' ELSE 'EQUAL' END"
        )
    )
    op.alter_column("expense_versions", "allocation_mode", server_default=None)

    op.add_column(
        "expense_versions",
        sa.Column("payer_allocation_mode", sa.String(length=28), nullable=False, server_default="EQUAL"),
    )
    op.alter_column("expense_versions", "payer_allocation_mode", server_default=None)

    op.add_column(
        "expense_allocations",
        sa.Column("split_value_source", sa.String(length=20), nullable=False, server_default="UNAVAILABLE"),
    )
    op.execute(
        sa.text(
            "UPDATE expense_allocations SET "
            "split_value = share_amount_paise::text, split_value_source = 'RECOVERED_EXACT' "
            "WHERE allocation_method = 'CUSTOM_AMOUNT'"
        )
    )
    op.execute(
        sa.text(
            "UPDATE expense_allocations SET split_value_source = 'NOT_NEEDED' "
            "WHERE allocation_method = 'EQUAL'"
        )
    )
    op.alter_column("expense_allocations", "split_value_source", server_default=None)

    op.add_column(
        "expense_payer_allocations",
        sa.Column("split_value_source", sa.String(length=20), nullable=False, server_default="UNAVAILABLE"),
    )
    op.execute(
        sa.text("UPDATE expense_payer_allocations SET split_value_source = 'NOT_NEEDED' WHERE allocation_method = 'EQUAL'")
    )
    op.alter_column("expense_payer_allocations", "split_value_source", server_default=None)


def downgrade() -> None:
    op.drop_column("expense_payer_allocations", "split_value_source")
    op.drop_column("expense_allocations", "split_value_source")
    op.drop_column("expense_versions", "payer_allocation_mode")
    op.drop_column("expense_versions", "allocation_mode")
