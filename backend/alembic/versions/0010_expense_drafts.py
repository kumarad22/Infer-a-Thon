"""Persist AI expense drafts and clarification summaries."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0010_expense_drafts"
down_revision: Union[str, None] = "0009_message_agent_reply"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "expense_drafts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_member_id", sa.Uuid(), nullable=False),
        sa.Column("source_message_id", sa.Uuid(), nullable=True),
        sa.Column("submitted_expense_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("draft_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("missing_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("last_question", sa.Text(), nullable=True),
        sa.Column("interpretation_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_member_id"], ["group_members.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["submitted_expense_id"], ["expenses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_message_id", name="uq_expense_drafts_source_message"),
        sa.UniqueConstraint("submitted_expense_id", name="uq_expense_drafts_submitted_expense"),
    )
    op.create_index("ix_expense_drafts_group_id", "expense_drafts", ["group_id"])
    op.create_index("ix_expense_drafts_created_by_member_id", "expense_drafts", ["created_by_member_id"])
    op.create_index("ix_expense_drafts_status", "expense_drafts", ["status"])
    op.add_column("messages", sa.Column("agent_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("messages", sa.Column("expense_draft_id", sa.Uuid(), nullable=True))
    op.create_index("ix_messages_expense_draft_id", "messages", ["expense_draft_id"])
    op.create_foreign_key(
        "fk_messages_expense_draft_id_expense_drafts",
        "messages",
        "expense_drafts",
        ["expense_draft_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_messages_expense_draft_id_expense_drafts", "messages", type_="foreignkey")
    op.drop_index("ix_messages_expense_draft_id", table_name="messages")
    op.drop_column("messages", "expense_draft_id")
    op.drop_column("messages", "agent_summary")
    op.drop_index("ix_expense_drafts_status", table_name="expense_drafts")
    op.drop_index("ix_expense_drafts_created_by_member_id", table_name="expense_drafts")
    op.drop_index("ix_expense_drafts_group_id", table_name="expense_drafts")
    op.drop_table("expense_drafts")
