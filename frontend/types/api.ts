import type { GroupMessage, GroupMember, TripGroup } from "@/types/domain";

export type CreateGroupRequest = Pick<TripGroup, "name" | "startDate" | "endDate"> & {
  initialMembers: Array<Pick<GroupMember, "displayName" | "aliases">>;
};

export type CreateMemberRequest = Pick<GroupMember, "displayName" | "aliases"> & {
  status: Extract<GroupMember["status"], "ACTIVE" | "INVITED">;
};

export type CreateMessageRequest = Pick<GroupMessage, "senderMemberId" | "content">;

/** Frontend-facing contract for the FastAPI group, member, and message endpoints. */
export interface GroupExpenseApi {
  listGroups(): Promise<TripGroup[]>;
  createGroup(input: CreateGroupRequest): Promise<TripGroup>;
  deleteGroup(groupId: string): Promise<void>;
  addMember(groupId: string, input: CreateMemberRequest): Promise<GroupMember>;
  updateMember(memberId: string, input: Partial<Pick<GroupMember, "displayName">>): Promise<GroupMember>;
  replaceAliases(memberId: string, aliases: string[]): Promise<GroupMember>;
  acceptInvitation(invitationId: string): Promise<GroupMember>;
  sendMessage(groupId: string, input: CreateMessageRequest): Promise<GroupMessage>;
}
