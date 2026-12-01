from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database.session import get_db
from app.models import GroupMember, MemberAlias
from app.schemas.members import AliasesReplace, AliasCreate, AliasRead, MemberRead, MemberUpdate

router = APIRouter(tags=["members"])


@router.patch("/members/{member_id}", response_model=MemberRead)
def update_member(member_id: UUID, payload: MemberUpdate, db: Session = Depends(get_db)) -> GroupMember:
    member = db.get(GroupMember, member_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found.")
    if payload.display_name is not None:
        member.display_name = payload.display_name.strip()
    db.commit()
    statement = (
        select(GroupMember)
        .where(GroupMember.id == member_id)
        .options(selectinload(GroupMember.aliases), selectinload(GroupMember.invitations))
    )
    return db.scalar(statement)


@router.post("/members/{member_id}/aliases", response_model=AliasRead, status_code=status.HTTP_201_CREATED)
def add_alias(member_id: UUID, payload: AliasCreate, db: Session = Depends(get_db)) -> MemberAlias:
    member = db.get(GroupMember, member_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found.")

    alias = MemberAlias(member_id=member_id, alias=payload.alias.strip())
    db.add(alias)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That alias already exists for this member.") from exc
    db.refresh(alias)
    return alias


@router.put("/members/{member_id}/aliases", response_model=MemberRead)
def replace_aliases(member_id: UUID, payload: AliasesReplace, db: Session = Depends(get_db)) -> GroupMember:
    member = db.scalar(
        select(GroupMember)
        .where(GroupMember.id == member_id)
        .options(selectinload(GroupMember.aliases), selectinload(GroupMember.invitations))
    )
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found.")

    values: list[str] = []
    seen: set[str] = set()
    for value in payload.aliases:
        alias = value.strip()
        key = alias.casefold()
        if alias and key not in seen:
            values.append(alias)
            seen.add(key)
    member.aliases.clear()
    db.flush()
    member.aliases.extend(MemberAlias(alias=value) for value in values)
    db.commit()
    return member


@router.get("/members/{member_id}", response_model=MemberRead)
def read_member(member_id: UUID, db: Session = Depends(get_db)) -> GroupMember:
    statement = (
        select(GroupMember)
        .where(GroupMember.id == member_id)
        .options(selectinload(GroupMember.aliases), selectinload(GroupMember.invitations))
    )
    member = db.scalar(statement)
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found.")
    return member
