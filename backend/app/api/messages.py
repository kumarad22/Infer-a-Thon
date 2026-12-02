from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import GroupMember, Message
from app.schemas.messages import MessageCreate, MessageRead
from app.services.group_service import get_group
from app.services.expense_draft_service import process_expense_message

router = APIRouter(tags=["messages"])


@router.get("/groups/{group_id}/messages", response_model=list[MessageRead])
def list_messages(group_id: UUID, db: Session = Depends(get_db)) -> list[Message]:
    get_group(db, group_id)
    statement = select(Message).where(Message.group_id == group_id).order_by(Message.timestamp, Message.id)
    return list(db.scalars(statement).all())


@router.post("/groups/{group_id}/messages", response_model=MessageRead, status_code=status.HTTP_201_CREATED)
def create_message(group_id: UUID, payload: MessageCreate, db: Session = Depends(get_db)) -> Message:
    get_group(db, group_id)
    sender = db.scalar(select(GroupMember).where(GroupMember.id == payload.sender_member_id, GroupMember.group_id == group_id))
    if sender is None:
        raise HTTPException(status_code=404, detail="Sender is not a member of this group.")
    if sender.membership_status != "ACTIVE":
        raise HTTPException(status_code=422, detail="Only active members can send messages.")

    message = Message(
        group_id=group_id,
        sender_member_id=sender.id,
        message_type="TEXT",
        text_content=payload.content.strip(),
        processing_status="PROCESSING",
    )
    if not message.text_content:
        raise HTTPException(status_code=422, detail="Message text cannot be blank.")
    db.add(message)
    db.commit()
    db.refresh(message)
    processing_status, agent_response, expense_draft_id, agent_summary = process_expense_message(
        db,
        group_id=group_id,
        current_message_id=message.id,
        sender=sender,
        text=message.text_content,
        expense_draft_id=payload.expense_draft_id,
    )
    message.processing_status = processing_status
    message.agent_response = agent_response
    message.expense_draft_id = expense_draft_id
    message.agent_summary = agent_summary
    db.commit()
    db.refresh(message)
    return message
