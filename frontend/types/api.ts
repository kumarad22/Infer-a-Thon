import type { GroupMessage, GroupMember, TripGroup } from "@/types/domain";

export type CreateGroupRequest = Pick<TripGroup, "name" | "startDate" | "endDate"> & {
  initialMembers: Array<Pick<GroupMember, "displayName" | "aliases">>;
};

export type CreateMemberRequest = Pick<GroupMember, "displayName" | "aliases"> & {
  membershipStatus: GroupMember["status"];
};

export type CreateMessageRequest = Pick<GroupMessage, "senderMemberId" | "content">;

/**
 * Frontend-facing contract for the planned FastAPI endpoints. The current UI
 * uses the local workspace adapter until these endpoints are implemented.
 */
export interface GroupExpenseApi {
  listGroups(): Promise<TripGroup[]>;
  createGroup(input: CreateGroupRequest): Promise<TripGroup>;
  addMember(groupId: string, input: CreateMemberRequest): Promise<GroupMember>;
  sendMessage(groupId: string, input: CreateMessageRequest): Promise<GroupMessage>;
}
