"""Store a deterministic assistant reply alongside a chat message."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009_message_agent_reply"
down_revision: Union[str, None] = "0008_exact_split_history"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("agent_response", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "agent_response")
