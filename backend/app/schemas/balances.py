from uuid import UUID

from app.schemas.common import APIModel


class MemberBalanceRead(APIModel):
    member_id: UUID
    member_name: str
    net_balance_paise: int


class SuggestedTransferRead(APIModel):
    from_member_id: UUID
    from_member_name: str
    to_member_id: UUID
    to_member_name: str
    amount_paise: int


class GroupBalanceRead(APIModel):
    group_id: UUID
    currency: str
    members: list[MemberBalanceRead]
    suggested_transfers: list[SuggestedTransferRead]
