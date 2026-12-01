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
