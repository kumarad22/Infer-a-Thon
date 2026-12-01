from datetime import datetime, timezone
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.session import get_db
from app.models import GroupMember, Invitation
from app.schemas.invitations import InvitationCreate, InvitationRead
from app.schemas.members import MemberRead
from app.services.group_service import get_group

router = APIRouter(tags=["invitations"])


@router.post("/groups/{group_id}/invitations", response_model=InvitationRead, status_code=status.HTTP_201_CREATED)
def create_invitation(group_id: UUID, payload: InvitationCreate, db: Session = Depends(get_db)) -> Invitation:
    get_group(db, group_id)
    member = db.scalar(select(GroupMember).where(GroupMember.id == payload.member_id, GroupMember.group_id == group_id))
    if member is None:
        raise HTTPException(status_code=404, detail="Member is not part of this group.")
    if member.membership_status == "ACTIVE":
        raise HTTPException(status_code=409, detail="This member is already active.")

    invitation = db.scalar(select(Invitation).where(Invitation.member_id == member.id, Invitation.status == "PENDING"))
    if invitation is not None:
        return invitation

    invitation = Invitation(group_id=group_id, member_id=member.id, reference=secrets.token_urlsafe(18))
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    return invitation


@router.post("/invitations/{invitation_id}/accept", response_model=MemberRead)
def accept_invitation(invitation_id: UUID, db: Session = Depends(get_db)) -> GroupMember:
    invitation = db.get(Invitation, invitation_id)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    if invitation.status != "PENDING":
        raise HTTPException(status_code=409, detail="This invitation is no longer pending.")

    member = db.get(GroupMember, invitation.member_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Invited member not found.")
    invitation.status = "ACCEPTED"
    invitation.accepted_at = datetime.now(timezone.utc)
    member.membership_status = "ACTIVE"
    db.commit()

    statement = (
        select(GroupMember)
        .where(GroupMember.id == member.id)
        .options(selectinload(GroupMember.aliases), selectinload(GroupMember.invitations))
    )
    return db.scalar(statement)


@router.get("/invitations/{invitation_id}", response_model=InvitationRead)
def read_invitation(invitation_id: UUID, db: Session = Depends(get_db)) -> Invitation:
    invitation = db.get(Invitation, invitation_id)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    return invitation
