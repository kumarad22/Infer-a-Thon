from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.session import get_db
from app.models import Group, GroupMember
from app.schemas.groups import GroupCreate, GroupRead
from app.schemas.members import MemberCreate, MemberRead
from app.services.group_service import get_group
from app.services.member_service import add_member

router = APIRouter(prefix="/groups", tags=["groups"])


@router.post("", response_model=GroupRead, status_code=status.HTTP_201_CREATED)
def create_group(payload: GroupCreate, db: Session = Depends(get_db)) -> Group:
    group = Group(
        name=payload.name.strip(),
        trip_start_date=payload.start_date,
        trip_end_date=payload.end_date,
        currency="INR",
    )
    db.add(group)
    db.flush()

    for member in payload.initial_members:
        add_member(db, group.id, member.display_name, member.aliases, member.status)

    db.commit()
    return get_group(db, group.id)


@router.get("", response_model=list[GroupRead])
def list_groups(db: Session = Depends(get_db)) -> list[Group]:
    group_ids = db.scalars(select(Group.id).order_by(Group.created_at.desc())).all()
    return [get_group(db, group_id) for group_id in group_ids]


@router.get("/{group_id}", response_model=GroupRead)
def read_group(group_id: UUID, db: Session = Depends(get_db)) -> Group:
    return get_group(db, group_id)


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(group_id: UUID, db: Session = Depends(get_db)) -> None:
    group = get_group(db, group_id)
    db.delete(group)
    db.commit()


@router.get("/{group_id}/members", response_model=list[MemberRead])
def list_members(group_id: UUID, db: Session = Depends(get_db)) -> list[GroupMember]:
    get_group(db, group_id)
    statement = (
        select(GroupMember)
        .where(GroupMember.group_id == group_id)
        .options(selectinload(GroupMember.aliases), selectinload(GroupMember.invitations))
        .order_by(GroupMember.created_at)
    )
    return list(db.scalars(statement).all())


@router.post("/{group_id}/members", response_model=MemberRead, status_code=status.HTTP_201_CREATED)
def create_member(group_id: UUID, payload: MemberCreate, db: Session = Depends(get_db)) -> GroupMember:
    get_group(db, group_id)
    member = add_member(db, group_id, payload.display_name, payload.aliases, payload.status)
    db.commit()
    statement = (
        select(GroupMember)
        .where(GroupMember.id == member.id)
        .options(selectinload(GroupMember.aliases), selectinload(GroupMember.invitations))
    )
    return db.scalar(statement)
