import type { CreateDisputeRequest, CreateExpenseRequest, CreateGroupRequest, CreateMemberRequest, CreateMessageRequest, DisputeMemberRequest, EditDisputeRequest, ExpenseDecisionRequest, ExpenseManageRequest, GroupExpenseApi, ReviseExpenseRequest } from "@/types/api";
import type { ExpenseProposal, GroupBalance, GroupMember, GroupMessage, TripGroup } from "@/types/domain";

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });

  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(body?.detail ?? `API request failed (${response.status}).`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

function json(body: unknown): RequestInit {
  return { method: "POST", body: JSON.stringify(body) };
}

export const apiClient: GroupExpenseApi = {
  listGroups: () => request<TripGroup[]>("/groups"),
  createGroup: (input: CreateGroupRequest) => request<TripGroup>("/groups", json(input)),
  deleteGroup: (groupId: string) => request<void>(`/groups/${groupId}`, { method: "DELETE" }),
  addMember: (groupId: string, input: CreateMemberRequest) => request<GroupMember>(`/groups/${groupId}/members`, json(input)),
  updateMember: (memberId: string, input: Partial<Pick<GroupMember, "displayName">>) => request<GroupMember>(`/members/${memberId}`, { method: "PATCH", body: JSON.stringify(input), headers: { "Content-Type": "application/json" } }),
  replaceAliases: (memberId: string, aliases: string[]) => request<GroupMember>(`/members/${memberId}/aliases`, { method: "PUT", body: JSON.stringify({ aliases }), headers: { "Content-Type": "application/json" } }),
  acceptInvitation: (invitationId: string) => request<GroupMember>(`/invitations/${invitationId}/accept`, { method: "POST" }),
  sendMessage: (groupId: string, input: CreateMessageRequest) => request<GroupMessage>(`/groups/${groupId}/messages`, json(input)),
  listExpenses: (groupId: string) => request<ExpenseProposal[]>(`/groups/${groupId}/expenses`),
  getBalances: (groupId: string) => request<GroupBalance>(`/groups/${groupId}/balances`),
  createExpense: (groupId: string, input: CreateExpenseRequest) => request<ExpenseProposal>(`/groups/${groupId}/expenses`, json(input)),
  approveExpense: (expenseId: string, input: ExpenseDecisionRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/approve`, json(input)),
  rejectExpense: (expenseId: string, input: ExpenseDecisionRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/reject`, json(input)),
  reviseExpense: (expenseId: string, input: ReviseExpenseRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/revise`, { method: "PUT", body: JSON.stringify(input) }),
  raiseDispute: (expenseId: string, input: CreateDisputeRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/disputes`, json(input)),
  reviseDispute: (expenseId: string, disputeId: string, input: ReviseExpenseRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/disputes/${disputeId}/revise`, { method: "PUT", body: JSON.stringify(input) }),
  editDispute: (expenseId: string, disputeId: string, input: EditDisputeRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/disputes/${disputeId}`, { method: "PATCH", body: JSON.stringify(input) }),
  withdrawDispute: (expenseId: string, disputeId: string, input: DisputeMemberRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/disputes/${disputeId}`, { method: "DELETE", body: JSON.stringify(input) }),
  voidExpense: (expenseId: string, input: ExpenseManageRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/void`, json(input)),
};
