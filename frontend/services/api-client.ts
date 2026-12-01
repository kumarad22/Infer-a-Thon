import type { CreateExpenseRequest, CreateGroupRequest, CreateMemberRequest, CreateMessageRequest, ExpenseDecisionRequest, GroupExpenseApi } from "@/types/api";
import type { ExpenseProposal, GroupMember, GroupMessage, TripGroup } from "@/types/domain";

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
  createExpense: (groupId: string, input: CreateExpenseRequest) => request<ExpenseProposal>(`/groups/${groupId}/expenses`, json(input)),
  approveExpense: (expenseId: string, input: ExpenseDecisionRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/approve`, json(input)),
  rejectExpense: (expenseId: string, input: ExpenseDecisionRequest) => request<ExpenseProposal>(`/expenses/${expenseId}/reject`, json(input)),
};
