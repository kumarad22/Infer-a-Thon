"""Enforce positive totals for every expense proposal version."""

from typing import Sequence, Union

from alembic import op


revision: str = "0004_expense_version_total_check"
down_revision: Union[str, None] = "0003_expense_version_snapshots"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_expense_versions_positive_total",
        "expense_versions",
        "total_amount_paise > 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_expense_versions_positive_total", "expense_versions", type_="check")
