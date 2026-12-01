from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import APIModel


class MemberCreate(APIModel):
    display_name: str = Field(min_length=1, max_length=100)
    aliases: list[str] = Field(default_factory=list)
    status: Literal["ACTIVE", "INVITED"] = "ACTIVE"


class MemberRead(APIModel):
    id: UUID
    display_name: str
    status: str
    aliases: list[str] = Field(validation_alias="alias_names")
    invitation_id: UUID | None = None
    created_at: datetime


class AliasCreate(APIModel):
    alias: str = Field(min_length=1, max_length=100)


class AliasesReplace(APIModel):
    aliases: list[str] = Field(default_factory=list)


class MemberUpdate(APIModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)


class AliasRead(APIModel):
    id: UUID
    member_id: UUID
    alias: str
    created_at: datetime
