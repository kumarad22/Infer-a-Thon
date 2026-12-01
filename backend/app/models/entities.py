from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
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
