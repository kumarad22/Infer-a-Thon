import type { ExpenseProposal, GroupMessage, GroupMember, TripGroup } from "@/types/domain";

export type CreateGroupRequest = Pick<TripGroup, "name" | "startDate" | "endDate"> & {
  initialMembers: Array<Pick<GroupMember, "displayName" | "aliases">>;
};

export type CreateMemberRequest = Pick<GroupMember, "displayName" | "aliases"> & {
  status: Extract<GroupMember["status"], "ACTIVE" | "INVITED">;
};

export type CreateMessageRequest = Pick<GroupMessage, "senderMemberId" | "content">;

export type CreateExpenseRequest = {
  title: string;
  totalAmountPaise: number;
  payerMemberId: string;
  createdByMemberId: string;
  participantMemberIds: string[];
  expenseDate: string;
};

export type ExpenseDecisionRequest = {
  memberId: string;
  versionNumber: number;
};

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
  listExpenses(groupId: string): Promise<ExpenseProposal[]>;
  createExpense(groupId: string, input: CreateExpenseRequest): Promise<ExpenseProposal>;
  approveExpense(expenseId: string, input: ExpenseDecisionRequest): Promise<ExpenseProposal>;
  rejectExpense(expenseId: string, input: ExpenseDecisionRequest): Promise<ExpenseProposal>;
}
