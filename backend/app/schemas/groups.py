from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import AliasChoices, Field, model_validator

from app.schemas.common import APIModel
from app.schemas.members import MemberRead
from app.schemas.messages import MessageRead


class InitialMember(APIModel):
    display_name: str = Field(min_length=1, max_length=100)
    aliases: list[str] = Field(default_factory=list)
    status: Literal["ACTIVE", "INVITED"] = "ACTIVE"


class GroupCreate(APIModel):
    name: str = Field(min_length=1, max_length=120)
    start_date: date = Field(validation_alias=AliasChoices("trip_start_date", "start_date", "startDate"))
    end_date: date = Field(validation_alias=AliasChoices("trip_end_date", "end_date", "endDate"))
    initial_members: list[InitialMember] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.end_date < self.start_date:
            raise ValueError("Trip end date must be on or after the start date.")
        return self


class GroupRead(APIModel):
    id: UUID
    name: str
    start_date: date
    end_date: date
    currency: str
    status: str
    created_at: datetime
    members: list[MemberRead] = Field(default_factory=list)
    messages: list[MessageRead] = Field(default_factory=list)
