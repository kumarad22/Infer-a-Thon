import type { ExpenseProposal, GroupBalance, GroupMessage, GroupMember, TripGroup } from "@/types/domain";

export type AllocationInput = { memberId: string; value: number | string };
export type ExpenseAllocationType = "EQUAL" | "WEIGHT" | "PERCENTAGE" | "CUSTOM_AMOUNT";
export type ExpenseAllocationMode = "EQUAL" | "PERCENTAGE" | "BY_SHARE" | "CUSTOM_PERCENTAGE" | "CUSTOM_SHARE" | "CUSTOM_AMOUNT";

export type CreateGroupRequest = Pick<TripGroup, "name" | "startDate" | "endDate"> & {
  initialMembers: Array<Pick<GroupMember, "displayName" | "aliases">>;
};

export type CreateMemberRequest = Pick<GroupMember, "displayName" | "aliases"> & {
  status: Extract<GroupMember["status"], "ACTIVE" | "INVITED">;
};

export type CreateMessageRequest = Pick<GroupMessage, "senderMemberId" | "content"> & {
  expenseDraftId?: string | null;
};

export type CreateExpenseRequest = {
  title: string;
  totalAmountPaise: number;
  payerMemberId: string;
  payerMemberIds: string[];
  payerAllocationType: ExpenseAllocationType;
  payerAllocationMode: ExpenseAllocationMode;
  payerAllocationValues: AllocationInput[];
  createdByMemberId: string;
  participantMemberIds: string[];
  expenseDate: string;
  allocationType: ExpenseAllocationType;
  allocationMode: ExpenseAllocationMode;
  allocationValues: AllocationInput[];
};

export type ExpenseDecisionRequest = {
  memberId: string;
  versionNumber: number;
};

export type ReviseExpenseRequest = ExpenseDecisionRequest & {
  payerMemberId: string;
  payerMemberIds: string[];
  payerAllocationType: ExpenseAllocationType;
  payerAllocationMode: ExpenseAllocationMode;
  payerAllocationValues: AllocationInput[];
  title: string;
  totalAmountPaise: number;
  participantMemberIds: string[];
  expenseDate: string;
  allocationType: ExpenseAllocationType;
  allocationMode: ExpenseAllocationMode;
  allocationValues: AllocationInput[];
};

export type CreateDisputeRequest = {
  memberId: string;
  description: string;
};

export type EditDisputeRequest = CreateDisputeRequest;
export type DisputeMemberRequest = { memberId: string };
export type ExpenseManageRequest = { memberId: string };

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
  getBalances(groupId: string): Promise<GroupBalance>;
  createExpense(groupId: string, input: CreateExpenseRequest): Promise<ExpenseProposal>;
  approveExpense(expenseId: string, input: ExpenseDecisionRequest): Promise<ExpenseProposal>;
  rejectExpense(expenseId: string, input: ExpenseDecisionRequest): Promise<ExpenseProposal>;
  reviseExpense(expenseId: string, input: ReviseExpenseRequest): Promise<ExpenseProposal>;
  raiseDispute(expenseId: string, input: CreateDisputeRequest): Promise<ExpenseProposal>;
  reviseDispute(expenseId: string, disputeId: string, input: ReviseExpenseRequest): Promise<ExpenseProposal>;
  editDispute(expenseId: string, disputeId: string, input: EditDisputeRequest): Promise<ExpenseProposal>;
  withdrawDispute(expenseId: string, disputeId: string, input: DisputeMemberRequest): Promise<ExpenseProposal>;
  voidExpense(expenseId: string, input: ExpenseManageRequest): Promise<ExpenseProposal>;
}
