import secrets
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import GroupMember, Invitation, MemberAlias


def add_member(
    db: Session,
    group_id: UUID,
    display_name: str,
    aliases: list[str],
    status: str,
) -> GroupMember:
    member = GroupMember(
        group_id=group_id,
        display_name=display_name.strip(),
        membership_status=status,
        aliases=[MemberAlias(alias=alias.strip()) for alias in dict.fromkeys(a.strip() for a in aliases if a.strip())],
    )
    db.add(member)
    db.flush()

    if status == "INVITED":
        db.add(Invitation(
            group_id=group_id,
            member_id=member.id,
            reference=secrets.token_urlsafe(18),
        ))
        db.flush()

    return member
