export type MembershipStatus = "ACTIVE" | "INVITED" | "DECLINED" | "REMOVED";

export type GroupMember = {
  id: string;
  displayName: string;
  aliases: string[];
  status: MembershipStatus;
  invitationId?: string | null;
  createdAt: string;
};

export type GroupMessage = {
  id: string;
  senderMemberId: string;
  content: string;
  agentResponse?: string | null;
  agentSummary?: {
    facts: Array<{ label: string; value: string; basis: "STATED" | "INFERRED" | "CALCULATED" }>;
    missingFields: string[];
    draftStatus: string | null;
  } | null;
  expenseDraftId?: string | null;
  createdAt: string;
};

export type ExpenseAllocation = {
  memberId: string;
  memberName: string;
  shareAmountPaise: number;
  allocationMethod: string;
  splitValue: string | null;
  splitValueSource: "ORIGINAL" | "RECOVERED_EXACT" | "UNAVAILABLE" | "NOT_NEEDED" | string;
};

export type ExpensePayerAllocation = {
  memberId: string;
  memberName: string;
  amountPaise: number;
  allocationMethod: string;
  splitValue: string | null;
  splitValueSource: "ORIGINAL" | "RECOVERED_EXACT" | "UNAVAILABLE" | "NOT_NEEDED" | string;
};

export type ExpenseApproval = {
  memberId: string;
  memberName: string;
  approvalType: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | string;
};

export type ExpenseVersion = {
  versionNumber: number;
  title: string;
  totalAmountPaise: number;
  expenseDate: string;
  allocationType: string;
  allocationMode: string;
  payerAllocationType: string;
  payerAllocationMode: string;
  changeReason: string | null;
  isDormant: boolean;
  createdAt: string;
  allocations: ExpenseAllocation[];
  payerAllocations: ExpensePayerAllocation[];
};

export type ExpenseProposal = {
  id: string;
  groupId: string;
  title: string;
  totalAmountPaise: number;
  currency: string;
  payerMemberId: string;
  payerName: string;
  createdByMemberId: string;
  expenseDate: string;
  allocationType: string;
  allocationMode: string;
  payerAllocationType: string;
  payerAllocationMode: string;
  status: "PENDING_APPROVAL" | "PENDING_CORRECTION_APPROVAL" | "PENDING_DISPUTE_APPROVAL" | "CONFIRMED" | "DISPUTED" | "REJECTED" | "VOIDED";
  currentVersion: number;
  confirmedVersion: number | null;
  createdAt: string;
  confirmedAt: string | null;
  approvalStatus: "PENDING" | "APPROVED" | "REJECTED" | "MISSING";
  allocations: ExpenseAllocation[];
  payerAllocations: ExpensePayerAllocation[];
  approvals: ExpenseApproval[];
  versions: ExpenseVersion[];
  disputes: ExpenseDispute[];
};

export type ExpenseDispute = {
  id: string;
  raisedByMemberId: string;
  raisedByName: string;
  description: string;
  status: string;
  createdAt: string;
  resolvedAt: string | null;
};

export type MemberBalance = {
  memberId: string;
  memberName: string;
  netBalancePaise: number;
};

export type SuggestedTransfer = {
  fromMemberId: string;
  fromMemberName: string;
  toMemberId: string;
  toMemberName: string;
  amountPaise: number;
};

export type GroupBalance = {
  groupId: string;
  currency: string;
  members: MemberBalance[];
  suggestedTransfers: SuggestedTransfer[];
};

export type TripGroup = {
  id: string;
  name: string;
  startDate: string;
  endDate: string;
  status: "ACTIVE" | "COMPLETED";
  members: GroupMember[];
  messages: GroupMessage[];
};

export type WorkspaceData = {
  groups: TripGroup[];
  selectedGroupId: string;
  selectedMemberId: string;
  demoDataVersion?: number;
};
