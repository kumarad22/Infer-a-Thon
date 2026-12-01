from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Group, GroupMember


def get_group(db: Session, group_id: UUID) -> Group:
    statement = (
        select(Group)
        .where(Group.id == group_id)
        .options(
            selectinload(Group.members).selectinload(GroupMember.aliases),
            selectinload(Group.members).selectinload(GroupMember.invitations),
            selectinload(Group.messages),
        )
    )
    group = db.scalar(statement)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found.")
    return group
