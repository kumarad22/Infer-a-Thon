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
  createdAt: string;
};

export type ExpenseAllocation = {
  memberId: string;
  memberName: string;
  shareAmountPaise: number;
  allocationMethod: string;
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
  status: "PENDING_APPROVAL" | "CONFIRMED" | "REJECTED" | string;
  currentVersion: number;
  createdAt: string;
  confirmedAt: string | null;
  approvalStatus: "PENDING" | "APPROVED" | "REJECTED" | "MISSING" | string;
  allocations: ExpenseAllocation[];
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
