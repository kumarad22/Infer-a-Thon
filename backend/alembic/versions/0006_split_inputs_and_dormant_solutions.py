"""Store allocation inputs and flag dormant proposal versions."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_split_inputs_dormant"
down_revision: Union[str, None] = "0005_expense_disputes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "expense_allocations",
        sa.Column("split_value", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "expense_versions",
        sa.Column("is_dormant", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.alter_column("expense_versions", "is_dormant", server_default=None)


def downgrade() -> None:
    op.drop_column("expense_versions", "is_dormant")
    op.drop_column("expense_allocations", "split_value")
