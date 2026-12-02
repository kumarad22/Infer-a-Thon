from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import Uuid

from app.database.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    trip_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    trip_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    members: Mapped[list["GroupMember"]] = relationship(back_populates="group", cascade="all, delete-orphan", order_by="GroupMember.created_at")
    messages: Mapped[list["Message"]] = relationship(back_populates="group", cascade="all, delete-orphan", order_by="Message.timestamp")
    expenses: Mapped[list["Expense"]] = relationship(back_populates="group", cascade="all, delete-orphan")

    @property
    def start_date(self) -> date:
        return self.trip_start_date

    @property
    def end_date(self) -> date:
        return self.trip_end_date


class GroupMember(Base):
    __tablename__ = "group_members"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    membership_status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    group: Mapped[Group] = relationship(back_populates="members")
    aliases: Mapped[list["MemberAlias"]] = relationship(back_populates="member", cascade="all, delete-orphan", order_by="MemberAlias.created_at")
    invitations: Mapped[list["Invitation"]] = relationship(back_populates="member", cascade="all, delete-orphan")

    @property
    def status(self) -> str:
        return self.membership_status

    @property
    def alias_names(self) -> list[str]:
        return [alias.alias for alias in self.aliases]

    @property
    def invitation_id(self) -> UUID | None:
        pending = next((invite for invite in self.invitations if invite.status == "PENDING"), None)
        return pending.id if pending else None


class MemberAlias(Base):
    __tablename__ = "member_aliases"
    __table_args__ = (UniqueConstraint("member_id", "alias", name="uq_member_alias"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="CASCADE"), nullable=False, index=True)
    alias: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    member: Mapped[GroupMember] = relationship(back_populates="aliases")


class Invitation(Base):
    __tablename__ = "invitations"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="CASCADE"), nullable=False, index=True)
    reference: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    member: Mapped[GroupMember] = relationship(back_populates="invitations")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    message_type: Mapped[str] = mapped_column(String(16), nullable=False, default="TEXT")
    text_content: Mapped[str] = mapped_column(Text, nullable=False)
    agent_response: Mapped[str | None] = mapped_column(Text)
    agent_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    expense_draft_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("expense_drafts.id", ondelete="SET NULL"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    processing_status: Mapped[str] = mapped_column(String(20), nullable=False, default="UNPROCESSED")

    group: Mapped[Group] = relationship(back_populates="messages")
    sender: Mapped[GroupMember] = relationship()

    @property
    def content(self) -> str:
        return self.text_content

    @property
    def created_at(self) -> datetime:
        return self.timestamp


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (CheckConstraint("total_amount_paise > 0", name="ck_expenses_positive_total"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    total_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    payer_member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    created_by_member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    allocation_type: Mapped[str] = mapped_column(String(24), nullable=False, default="EQUAL")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_APPROVAL", index=True)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    confirmed_version: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    group: Mapped[Group] = relationship(back_populates="expenses")
    payer: Mapped[GroupMember] = relationship(foreign_keys=[payer_member_id])
    creator: Mapped[GroupMember] = relationship(foreign_keys=[created_by_member_id])
    versions: Mapped[list["ExpenseVersion"]] = relationship(back_populates="expense", cascade="all, delete-orphan", order_by="ExpenseVersion.version_number")
    approvals: Mapped[list["ExpenseApproval"]] = relationship(back_populates="expense", cascade="all, delete-orphan")
    disputes: Mapped[list["Dispute"]] = relationship(back_populates="expense", cascade="all, delete-orphan")


class ExpenseDraft(Base):
    __tablename__ = "expense_drafts"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    source_message_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("messages.id", ondelete="SET NULL"), unique=True)
    submitted_expense_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("expenses.id", ondelete="SET NULL"), unique=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="COLLECTING_DETAILS", index=True)
    draft_data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    missing_fields: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    last_question: Mapped[str | None] = mapped_column(Text)
    interpretation_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class ExpenseVersion(Base):
    __tablename__ = "expense_versions"
    __table_args__ = (
        UniqueConstraint("expense_id", "version_number", name="uq_expense_version_number"),
        CheckConstraint("total_amount_paise > 0", name="ck_expense_versions_positive_total"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    expense_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("expenses.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    total_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    allocation_type: Mapped[str] = mapped_column(String(24), nullable=False, default="EQUAL")
    allocation_mode: Mapped[str] = mapped_column(String(28), nullable=False, default="EQUAL")
    payer_allocation_type: Mapped[str] = mapped_column(String(24), nullable=False, default="EQUAL")
    payer_allocation_mode: Mapped[str] = mapped_column(String(28), nullable=False, default="EQUAL")
    change_reason: Mapped[str | None] = mapped_column(Text)
    is_dormant: Mapped[bool] = mapped_column(default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    expense: Mapped[Expense] = relationship(back_populates="versions")
    allocations: Mapped[list["ExpenseAllocation"]] = relationship(back_populates="version", cascade="all, delete-orphan", order_by="ExpenseAllocation.position")
    payer_allocations: Mapped[list["ExpensePayerAllocation"]] = relationship(back_populates="version", cascade="all, delete-orphan", order_by="ExpensePayerAllocation.position")


class ExpensePayerAllocation(Base):
    __tablename__ = "expense_payer_allocations"
    __table_args__ = (
        UniqueConstraint("expense_version_id", "member_id", name="uq_expense_payer_allocation_member"),
        CheckConstraint("amount_paise >= 0", name="ck_expense_payer_allocations_nonnegative_amount"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    expense_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("expense_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    allocation_method: Mapped[str] = mapped_column(String(24), nullable=False, default="EQUAL")
    split_value: Mapped[str | None] = mapped_column(String(32))
    split_value_source: Mapped[str] = mapped_column(String(20), nullable=False, default="NOT_NEEDED")
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    version: Mapped[ExpenseVersion] = relationship(back_populates="payer_allocations")
    member: Mapped[GroupMember] = relationship()


class ExpenseAllocation(Base):
    __tablename__ = "expense_allocations"
    __table_args__ = (CheckConstraint("share_amount_paise >= 0", name="ck_expense_allocations_nonnegative_share"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    expense_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("expense_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    share_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    allocation_method: Mapped[str] = mapped_column(String(24), nullable=False, default="EQUAL")
    split_value: Mapped[str | None] = mapped_column(String(32))
    split_value_source: Mapped[str] = mapped_column(String(20), nullable=False, default="NOT_NEEDED")
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    version: Mapped[ExpenseVersion] = relationship(back_populates="allocations")
    member: Mapped[GroupMember] = relationship()


class ExpenseApproval(Base):
    __tablename__ = "approvals"
    __table_args__ = (
        UniqueConstraint("expense_id", "expense_version_id", "member_id", "approval_type", name="uq_expense_approval_per_version"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    expense_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("expenses.id", ondelete="CASCADE"), nullable=False, index=True)
    expense_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("expense_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    approval_type: Mapped[str] = mapped_column(String(32), nullable=False, default="INITIAL_PAYER_APPROVAL")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    comments: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    expense: Mapped[Expense] = relationship(back_populates="approvals")
    version: Mapped[ExpenseVersion] = relationship()
    member: Mapped[GroupMember] = relationship()


class Dispute(Base):
    __tablename__ = "disputes"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    expense_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("expenses.id", ondelete="CASCADE"), nullable=False, index=True)
    raised_by_member_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("group_members.id", ondelete="RESTRICT"), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    expense: Mapped[Expense] = relationship(back_populates="disputes")
    raised_by: Mapped[GroupMember] = relationship()
