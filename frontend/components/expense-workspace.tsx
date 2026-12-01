"use client";

import { FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";
import { apiClient } from "@/services/api-client";
import { createDemoWorkspace, createId, loadWorkspace, saveWorkspace } from "@/services/workspace-store";
import type { ExpenseProposal, GroupMember, MembershipStatus, TripGroup, WorkspaceData } from "@/types/domain";

const API_MODE = process.env.NEXT_PUBLIC_DATA_SOURCE === "api";

type IconName = "grid" | "chat" | "users" | "plus" | "chevron" | "search" | "calendar" | "send" | "smile" | "paperclip" | "more" | "close" | "check" | "arrow" | "spark" | "leaf" | "clock" | "back" | "edit" | "trash";

function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  const paths: Record<IconName, string> = {
    grid: "M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z",
    chat: "M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8z",
    users: "M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM20 8v6M23 11h-6",
    plus: "M12 5v14M5 12h14",
    chevron: "m9 18 6-6-6-6",
    search: "m21 21-4.3-4.3M19 10.5a8.5 8.5 0 1 1-17 0 8.5 8.5 0 0 1 17 0z",
    calendar: "M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2z",
    send: "m22 2-7 20-4-9-9-4 20-7zM22 2 11 13",
    smile: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM8 14s1.5 2 4 2 4-2 4-2M9 9h.01M15 9h.01",
    paperclip: "m21.4 11.1-8.5 8.5a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5",
    more: "M12 5h.01M12 12h.01M12 19h.01",
    close: "M18 6 6 18M6 6l12 12",
    check: "m5 12 4 4L19 6",
    arrow: "M7 17 17 7M7 7h10v10",
    spark: "m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3zM5 3v3M3.5 4.5h3M19 17v4M17 19h4",
    leaf: "M20.2 3.8C12.3 3.7 5 5.5 5 12.1A5.9 5.9 0 0 0 10.9 18c6.6 0 8.4-7.3 8.3-15.2zM4 21c3-5 7-8 12-11",
    clock: "M12 8v4l3 2M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z",
    back: "m15 18-6-6 6-6M9 12h12",
    edit: "M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L8 18l-4 1 1-4z",
    trash: "M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m4 4v6m6-6v6",
  };

  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}

function initials(name: string): string {
  return name.split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}

const avatarColors = ["sage", "peach", "lavender", "sky", "rose"];
function avatarColor(index: number): string {
  return avatarColors[index % avatarColors.length];
}

function formatTripDates(start: string, end: string): string {
  const options: Intl.DateTimeFormatOptions = { month: "short", day: "numeric" };
  const startDate = new Date(`${start}T12:00:00`);
  const endDate = new Date(`${end}T12:00:00`);
  const left = new Intl.DateTimeFormat("en-IN", options).format(startDate);
  const right = new Intl.DateTimeFormat("en-IN", { ...options, year: "numeric" }).format(endDate);
  return `${left} – ${right}`;
}

function formatTime(value: string): string {
  return new Intl.DateTimeFormat("en-IN", { hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(value));
}

function formatMoney(amountPaise: number): string {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(amountPaise / 100);
}

function rupeesToPaise(value: string): number | null {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  const rupees = Number(match[1]);
  const paise = Number((match[2] ?? "").padEnd(2, "0"));
  const total = rupees * 100 + paise;
  return Number.isSafeInteger(total) && total > 0 ? total : null;
}

function formatDay(value: string): string {
  return new Intl.DateTimeFormat("en-IN", { weekday: "long", month: "long", day: "numeric", timeZone: "Asia/Kolkata" }).format(new Date(value));
}

function Avatar({ name, index, className = "" }: { name: string; index: number; className?: string }) {
  return <span className={`avatar avatar-${avatarColor(index)} ${className}`} aria-label={name}>{initials(name)}</span>;
}

function Modal({ title, subtitle, onClose, children }: { title: string; subtitle: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <button className="icon-button modal-close" type="button" onClick={onClose} aria-label="Close"><Icon name="close" /></button>
        <p className="eyebrow">Trip settings</p>
        <h2 id="modal-title">{title}</h2>
        <p className="modal-subtitle">{subtitle}</p>
        {children}
      </section>
    </div>
  );
}

export default function ExpenseWorkspace() {
  const [workspace, setWorkspace] = useState<WorkspaceData>(() => API_MODE
    ? { groups: [], selectedGroupId: "", selectedMemberId: "" }
    : createDemoWorkspace());
  const [hydrated, setHydrated] = useState(false);
  const [activeView, setActiveView] = useState<"conversation" | "people">("conversation");
  const [messageDraft, setMessageDraft] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [modal, setModal] = useState<"create-group" | "manage-people" | "create-expense" | null>(null);
  const [notice, setNotice] = useState("");
  const [sendingMessage, setSendingMessage] = useState(false);
  const [apiConnected, setApiConnected] = useState(false);
  const [expensesByGroup, setExpensesByGroup] = useState<Record<string, ExpenseProposal[]>>({});
  const conversationScrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!API_MODE) {
      setWorkspace(loadWorkspace());
      setHydrated(true);
      return;
    }

    let active = true;
    apiClient.listGroups()
      .then((groups) => {
        if (!active) return;
        const firstGroup = groups[0];
        const firstMember = firstGroup?.members.find((member) => member.status === "ACTIVE");
        setWorkspace({
          groups,
          selectedGroupId: firstGroup?.id ?? "",
          selectedMemberId: firstMember?.id ?? "",
        });
        setApiConnected(true);
        setHydrated(true);
      })
      .catch((error: unknown) => {
        if (!active) return;
        setApiConnected(false);
        setNotice(error instanceof Error ? error.message : "Could not load groups from the API.");
        setHydrated(true);
      });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (hydrated && !API_MODE) saveWorkspace(workspace);
  }, [hydrated, workspace]);

  const selectedGroup = workspace.groups.find((group) => group.id === workspace.selectedGroupId) ?? workspace.groups[0];
  const activeMembers = selectedGroup?.members.filter((member) => member.status === "ACTIVE") ?? [];
  const selectedMember = activeMembers.find((member) => member.id === workspace.selectedMemberId) ?? activeMembers[0];
  const invitedCount = selectedGroup?.members.filter((member) => member.status === "INVITED").length ?? 0;
  const groupExpenses = selectedGroup ? expensesByGroup[selectedGroup.id] ?? [] : [];
  const selectedGroupId = selectedGroup?.id;

  useEffect(() => {
    if (!API_MODE || !selectedGroupId) return;
    const groupId = selectedGroupId;
    let active = true;
    apiClient.listExpenses(groupId)
      .then((expenses) => {
        if (active) setExpensesByGroup((current) => ({ ...current, [groupId]: expenses }));
      })
      .catch((error: unknown) => {
        if (active) setNotice(error instanceof Error ? error.message : "Could not load expense proposals.");
      });
    return () => { active = false; };
  }, [selectedGroupId]);

  useEffect(() => {
    if (activeView !== "conversation") return;
    const frame = window.requestAnimationFrame(() => {
      const conversation = conversationScrollRef.current;
      if (conversation) conversation.scrollTop = conversation.scrollHeight;
    });
    return () => window.cancelAnimationFrame(frame);
  }, [activeView, workspace.selectedGroupId, selectedGroup?.messages.length]);

  const filteredGroups = useMemo(() => workspace.groups.filter((group) => group.name.toLowerCase().includes(searchQuery.toLowerCase())), [workspace.groups, searchQuery]);

  function updateGroup(groupId: string, updater: (group: TripGroup) => TripGroup) {
    setWorkspace((current) => ({
      ...current,
      groups: current.groups.map((group) => group.id === groupId ? updater(group) : group),
    }));
  }

  function selectGroup(group: TripGroup) {
    const firstActiveMember = group.members.find((member) => member.status === "ACTIVE");
    setWorkspace((current) => ({ ...current, selectedGroupId: group.id, selectedMemberId: firstActiveMember?.id ?? "" }));
    setActiveView("conversation");
  }

  async function deleteGroup(group: TripGroup) {
    if (!window.confirm(`Delete “${group.name}” and all its members and messages? This cannot be undone.`)) return;
    try {
      if (API_MODE) await apiClient.deleteGroup(group.id);
      setWorkspace((current) => {
        const groups = current.groups.filter((item) => item.id !== group.id);
        const nextGroup = groups[0];
        const selectedGroupWasDeleted = current.selectedGroupId === group.id;
        return {
          ...current,
          groups,
          selectedGroupId: selectedGroupWasDeleted ? nextGroup?.id ?? "" : current.selectedGroupId,
          selectedMemberId: selectedGroupWasDeleted
            ? nextGroup?.members.find((member) => member.status === "ACTIVE")?.id ?? ""
            : current.selectedMemberId,
        };
      });
      setNotice(`“${group.name}” was deleted.`);
      setExpensesByGroup((current) => {
        const next = { ...current };
        delete next[group.id];
        return next;
      });
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not delete the trip.");
    }
  }

  async function createExpense(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!API_MODE || !selectedGroup || !selectedMember) return;
    const form = new FormData(event.currentTarget);
    const title = String(form.get("title") ?? "").trim();
    const totalAmountPaise = rupeesToPaise(String(form.get("amount") ?? ""));
    const payerMemberId = String(form.get("payerMemberId") ?? "");
    const participantMemberIds = form.getAll("participantMemberIds").map(String);
    const expenseDate = String(form.get("expenseDate") ?? "");
    if (!title || !totalAmountPaise || !payerMemberId || !participantMemberIds.length || !expenseDate) {
      setNotice("Enter an expense name, valid amount and date, payer, and at least one participant.");
      return;
    }
    try {
      const expense = await apiClient.createExpense(selectedGroup.id, {
        title,
        totalAmountPaise,
        payerMemberId,
        createdByMemberId: selectedMember.id,
        participantMemberIds,
        expenseDate,
      });
      setExpensesByGroup((current) => ({
        ...current,
        [selectedGroup.id]: [expense, ...(current[selectedGroup.id] ?? [])],
      }));
      setModal(null);
      setNotice("Expense proposal sent to the payer for approval.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not create the expense proposal.");
    }
  }

  async function decideExpense(expense: ExpenseProposal, approve: boolean) {
    if (!selectedMember || selectedMember.id !== expense.payerMemberId) {
      setNotice("Only the payer can approve or reject this proposal.");
      return;
    }
    try {
      const input = { memberId: selectedMember.id, versionNumber: expense.currentVersion };
      const updated = approve
        ? await apiClient.approveExpense(expense.id, input)
        : await apiClient.rejectExpense(expense.id, input);
      setExpensesByGroup((current) => ({
        ...current,
        [expense.groupId]: (current[expense.groupId] ?? []).map((item) => item.id === expense.id ? updated : item),
      }));
      setNotice(approve ? "Expense approved and confirmed." : "Expense proposal rejected.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not update the expense proposal.");
    }
  }

  async function sendMessage() {
    const content = messageDraft.trim();
    if (!content || !selectedGroup || !selectedMember || sendingMessage) return;
    setSendingMessage(true);
    try {
      if (API_MODE) {
        const message = await apiClient.sendMessage(selectedGroup.id, {
          senderMemberId: selectedMember.id,
          content,
        });
        updateGroup(selectedGroup.id, (group) => ({ ...group, messages: [...group.messages, message] }));
      } else {
        const message = { id: createId("message"), senderMemberId: selectedMember.id, content, createdAt: new Date().toISOString() };
        const nextWorkspace: WorkspaceData = {
          ...workspace,
          groups: workspace.groups.map((group) => group.id === selectedGroup.id
            ? { ...group, messages: [...group.messages, message] }
            : group),
        };
        setWorkspace(nextWorkspace);
        saveWorkspace(nextWorkspace);
      }
      setMessageDraft("");
    } catch (error) {
        if (API_MODE) setApiConnected(false);
      setNotice(error instanceof Error ? error.message : "Could not send the message.");
    } finally {
      setSendingMessage(false);
    }
  }

  function handleComposerSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendMessage();
  }

  function handleComposerKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage();
    }
  }

  async function createGroup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const name = String(form.get("name") ?? "").trim();
    const startDate = String(form.get("startDate") ?? "");
    const endDate = String(form.get("endDate") ?? "");
    const names = String(form.get("members") ?? "").split(/[\n,]/).map((name) => name.trim()).filter(Boolean);
    if (!name || !startDate || !endDate || endDate < startDate || names.length === 0) {
      setNotice("Add a trip name, valid dates, and at least one member.");
      return;
    }
    const uniqueNames = [...new Set(names.map((memberName) => memberName.replace(/\s+/g, " ")))];
    if (API_MODE) {
      try {
        const group = await apiClient.createGroup({
          name,
          startDate,
          endDate,
          initialMembers: uniqueNames.map((displayName) => ({ displayName, aliases: [] })),
        });
        const firstActive = group.members.find((member) => member.status === "ACTIVE");
        setWorkspace((current) => ({
          ...current,
          groups: [group, ...current.groups],
          selectedGroupId: group.id,
          selectedMemberId: firstActive?.id ?? "",
        }));
        setActiveView("conversation");
        setModal(null);
        setNotice("");
      } catch (error) {
        setNotice(error instanceof Error ? error.message : "Could not create the trip.");
      }
      return;
    }

    const members: GroupMember[] = uniqueNames.map((displayName) => ({
      id: createId("member"), displayName, aliases: [], status: "ACTIVE", createdAt: new Date().toISOString(),
    }));
    const group: TripGroup = {
      id: createId("trip"), name, startDate, endDate, status: "ACTIVE", members, messages: [],
    };
    setWorkspace((current) => ({ ...current, groups: [group, ...current.groups], selectedGroupId: group.id, selectedMemberId: members[0].id }));
    setActiveView("conversation");
    setModal(null);
    setNotice("");
  }

  async function addMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedGroup) return;
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const displayName = String(form.get("displayName") ?? "").trim().replace(/\s+/g, " ");
    const aliasText = String(form.get("aliases") ?? "");
    const status = String(form.get("status") ?? "ACTIVE") as MembershipStatus;
    if (!displayName) return;
    const aliases = [...new Set(aliasText.split(",").map((alias) => alias.trim()).filter(Boolean))];
    let member: GroupMember;
    if (API_MODE) {
      try {
        member = await apiClient.addMember(selectedGroup.id, {
          displayName,
          aliases,
          status: status === "INVITED" ? "INVITED" : "ACTIVE",
        });
      } catch (error) {
        setNotice(error instanceof Error ? error.message : "Could not add the member.");
        return;
      }
    } else {
      member = {
        id: createId("member"), displayName, aliases,
        status: status === "INVITED" ? "INVITED" : "ACTIVE",
        createdAt: new Date().toISOString(),
      };
    }
    updateGroup(selectedGroup.id, (group) => ({ ...group, members: [...group.members, member] }));
    if (member.status === "ACTIVE" && activeMembers.length === 0) {
      setWorkspace((current) => ({ ...current, selectedMemberId: member.id }));
    }
    formElement.reset();
  }

  async function updateMember(memberId: string, updates: Partial<Pick<GroupMember, "displayName" | "aliases" | "status">>) {
    if (!selectedGroup) return;
    if (API_MODE) {
      try {
        let updated = selectedGroup.members.find((member) => member.id === memberId);
        if (!updated) return;
        if (updates.displayName !== undefined) updated = await apiClient.updateMember(memberId, { displayName: updates.displayName });
        if (updates.aliases !== undefined) updated = await apiClient.replaceAliases(memberId, updates.aliases);
        updateGroup(selectedGroup.id, (group) => ({
          ...group,
          members: group.members.map((member) => member.id === memberId ? updated! : member),
        }));
      } catch (error) {
        setNotice(error instanceof Error ? error.message : "Could not update the member.");
      }
      return;
    }

    updateGroup(selectedGroup.id, (group) => ({ ...group, members: group.members.map((member) => member.id === memberId ? { ...member, ...updates } : member) }));
    if (updates.status === "ACTIVE") setNotice("Member accepted the invitation and is now active.");
  }

  async function acceptInvite(member: GroupMember) {
    if (API_MODE) {
      if (!selectedGroup || !member.invitationId) {
        setNotice("No pending invitation was found for this member.");
        return;
      }
      try {
        const accepted = await apiClient.acceptInvitation(member.invitationId);
        updateGroup(selectedGroup.id, (group) => ({ ...group, members: group.members.map((candidate) => candidate.id === member.id ? accepted : candidate) }));
        setNotice("Member accepted the invitation and is now active.");
      } catch (error) {
        setNotice(error instanceof Error ? error.message : "Could not accept the invitation.");
      }
      return;
    }
    await updateMember(member.id, { status: "ACTIVE" });
  }

  const messageDays = useMemo(() => {
    if (!selectedGroup) return [];
    const sorted = [...selectedGroup.messages].sort((a, b) => a.createdAt.localeCompare(b.createdAt));
    const buckets: { date: string; messages: typeof sorted }[] = [];
    sorted.forEach((message) => {
      const day = new Date(message.createdAt).toDateString();
      const bucket = buckets[buckets.length - 1];
      if (!bucket || new Date(bucket.messages[0].createdAt).toDateString() !== day) buckets.push({ date: message.createdAt, messages: [message] });
      else bucket.messages.push(message);
    });
    return buckets;
  }, [selectedGroup]);

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#home" aria-label="Gather home">
          <span className="brand-mark"><Icon name="leaf" size={21} /></span>
          <span className="brand-name">gather<span>.</span></span>
        </a>
        <div className="sidebar-label">WORKSPACE</div>
        <button className={`nav-link ${activeView === "conversation" ? "active" : ""}`} type="button" onClick={() => setActiveView("conversation")}><Icon name="grid" /><span>My trips</span><span className="nav-count">{workspace.groups.length}</span></button>
        <button className={`nav-link ${activeView === "people" ? "active" : ""}`} type="button" onClick={() => setActiveView("people")}><Icon name="users" /><span>People</span></button>
        <div className="trip-list-heading"><span className="sidebar-label">YOUR TRIPS</span><button className="tiny-add" type="button" onClick={() => setModal("create-group")} aria-label="Create trip"><Icon name="plus" size={16} /></button></div>
        <label className="search-field"><Icon name="search" size={16} /><input value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="Find a trip" aria-label="Find a trip" /></label>
        <div className="trip-list">
          {filteredGroups.map((group, index) => (
            <div className="trip-list-row" key={group.id}>
              <button className={`trip-link ${selectedGroup?.id === group.id ? "selected" : ""}`} type="button" onClick={() => selectGroup(group)}>
                <span className={`trip-icon trip-icon-${avatarColor(index)}`}>{group.name.split(/[ ,]/).filter(Boolean).slice(0, 2).map((word) => word[0]).join("").toUpperCase()}</span>
                <span className="trip-link-copy"><strong>{group.name}</strong><small>{formatTripDates(group.startDate, group.endDate)}</small></span>
                {selectedGroup?.id === group.id && <span className="selected-dot" />}
              </button>
              <button className="trip-delete-button" type="button" onClick={() => void deleteGroup(group)} aria-label={`Delete ${group.name}`} title={`Delete ${group.name}`}><Icon name="trash" size={15} /></button>
            </div>
          ))}
          {filteredGroups.length === 0 && <p className="empty-search">No trips match that search.</p>}
        </div>
        <button className="new-trip-button" type="button" onClick={() => setModal("create-group")}><Icon name="plus" size={17} /> Create a trip</button>
        <div className="sidebar-bottom">
          <div className="help-card"><span className="help-icon"><Icon name="spark" size={17} /></span><strong>Every split, understood.</strong><p>Your group’s shared space for spending and settling up.</p></div>
          <button className="profile-button" type="button" onClick={() => setModal("manage-people")}>
            <Avatar name={selectedMember?.displayName ?? "You"} index={0} />
            <span><strong>{selectedMember?.displayName ?? "Choose a member"}</strong><small>Acting as</small></span>
            <Icon name="chevron" size={16} />
          </button>
        </div>
      </aside>

      <section className="workspace-main">
        <header className="topbar">
          <div className="breadcrumbs"><span>My trips</span><Icon name="chevron" size={14} /><strong>{selectedGroup?.name ?? "Your trips"}</strong></div>
          <div className="topbar-actions"><span className="local-badge"><span /> {API_MODE ? apiConnected ? "Connected to trip server" : "Server unavailable" : "Changes saved on this device"}</span><button className="icon-button" type="button" onClick={() => setModal("manage-people")} aria-label="Manage group"><Icon name="more" /></button></div>
        </header>

        {selectedGroup ? (
          <div className="content-layout">
            <section className="main-column">
              <div className="trip-heading">
                <div className="trip-heading-copy"><div className="eyebrow"><span className="status-mark" /> UPCOMING TRIP</div><h1>{selectedGroup.name}</h1><div className="trip-meta"><span><Icon name="calendar" size={16} />{formatTripDates(selectedGroup.startDate, selectedGroup.endDate)}</span><span className="meta-separator" /><button className="members-summary" type="button" onClick={() => setActiveView("people")}><span className="avatar-stack">{activeMembers.slice(0, 3).map((member, index) => <Avatar key={member.id} name={member.displayName} index={index} />)}</span>{activeMembers.length} members{invitedCount > 0 && <span className="invited-inline">+{invitedCount} invited</span>}</button></div></div>
                <div className="trip-heading-actions"><button className="outline-button" type="button" onClick={() => setModal("manage-people")}><Icon name="users" size={16} /> Manage group</button><button className="danger-button" type="button" onClick={() => void deleteGroup(selectedGroup)}><Icon name="trash" size={15} /> Delete trip</button></div>
              </div>

              <div className="tab-bar" role="tablist" aria-label="Trip sections">
                <button role="tab" aria-selected={activeView === "conversation"} className={activeView === "conversation" ? "tab active" : "tab"} type="button" onClick={() => setActiveView("conversation")}><Icon name="chat" size={16} /> Conversation <span className="tab-count">{selectedGroup.messages.length}</span></button>
                <button role="tab" aria-selected={activeView === "people"} className={activeView === "people" ? "tab active" : "tab"} type="button" onClick={() => setActiveView("people")}><Icon name="users" size={16} /> People <span className="tab-count">{selectedGroup.members.length}</span></button>
              </div>

              {activeView === "conversation" ? (
                <section className="conversation-panel" aria-label="Shared group conversation">
                  <div className="conversation-scroll" ref={conversationScrollRef}>
                    {messageDays.length ? messageDays.map((day) => (
                      <div className="message-day" key={day.date}>
                        <div className="day-divider"><span>{formatDay(day.date)}</span></div>
                        {day.messages.map((message) => {
                          const memberIndex = selectedGroup.members.findIndex((member) => member.id === message.senderMemberId);
                          const member = selectedGroup.members[memberIndex];
                          const ownMessage = message.senderMemberId === selectedMember?.id;
                          return <article className={`message-row ${ownMessage ? "own-message" : ""}`} key={message.id}>
                            <Avatar name={member?.displayName ?? "Member"} index={Math.max(0, memberIndex)} />
                            <div className="message-body"><div className="message-byline"><strong>{member?.displayName ?? "Group member"}</strong><time>{formatTime(message.createdAt)}</time></div><div className="message-bubble">{message.content}</div></div>
                          </article>;
                        })}
                      </div>
                    )) : groupExpenses.length === 0 ? <div className="empty-conversation"><span className="empty-chat-icon"><Icon name="chat" size={25} /></span><h3>Start the conversation</h3><p>Share the plan, a useful link, or an expense with your group.</p></div> : null}
                    {groupExpenses.map((expense) => (
                      <article className="expense-card" key={expense.id}>
                        <div className="expense-card-heading"><span className="expense-card-label">EXPENSE PROPOSAL</span><span className={`expense-status expense-status-${expense.status.toLowerCase()}`}>{expense.status.replaceAll("_", " ")}</span></div>
                        <h3>{expense.title}</h3>
                        <div className="expense-summary"><strong>{formatMoney(expense.totalAmountPaise)}</strong><span>Paid by {expense.payerName}</span><span>{new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" }).format(new Date(`${expense.expenseDate}T12:00:00`))}</span></div>
                        <div className="expense-allocation-list" aria-label="Equal expense split">
                          {expense.allocations.map((allocation) => <div className="expense-allocation-row" key={allocation.memberId}><span>{allocation.memberName}</span><strong>{formatMoney(allocation.shareAmountPaise)}</strong></div>)}
                        </div>
                        {expense.status === "PENDING_APPROVAL" && (selectedMember?.id === expense.payerMemberId ? (
                          <div className="expense-card-actions"><button className="plain-button" type="button" onClick={() => void decideExpense(expense, false)}>Reject</button><button className="primary-button compact" type="button" onClick={() => void decideExpense(expense, true)}><Icon name="check" size={15} /> Approve</button></div>
                        ) : <p className="expense-waiting">Waiting for {expense.payerName} to review this split.</p>)}
                      </article>
                    ))}
                  </div>

                  <div className="composer-area">
                    <div className="composer-identity"><span>Sending as</span><label className="sender-select-wrap"><Avatar name={selectedMember?.displayName ?? "Select member"} index={Math.max(0, activeMembers.findIndex((member) => member.id === selectedMember?.id))} /><select aria-label="Select message sender" value={selectedMember?.id ?? ""} onChange={(event) => setWorkspace((current) => ({ ...current, selectedMemberId: event.target.value }))} disabled={!activeMembers.length}>{activeMembers.map((member) => <option key={member.id} value={member.id}>{member.displayName}</option>)}</select><span className="select-caret"><Icon name="chevron" size={14} /></span></label></div>
                    <form className="composer" onSubmit={handleComposerSubmit}><textarea aria-label="Write a message" value={messageDraft} onChange={(event) => setMessageDraft(event.target.value)} onKeyDown={handleComposerKey} placeholder="Message the group…" rows={2} disabled={!selectedMember} /><div className="composer-tools"><span className="composer-hint">Press <kbd>Enter</kbd> to send · <kbd>Shift + Enter</kbd> for a new line</span><div className="composer-actions">{API_MODE && <button className="expense-add-button" type="button" onClick={() => setModal("create-expense")} disabled={!selectedMember}><Icon name="plus" size={15} /> Expense</button>}<button className="icon-button composer-utility" type="button" title="Media uploads are coming in a later milestone" aria-label="Media uploads coming soon"><Icon name="paperclip" size={18} /></button><button className="icon-button composer-utility" type="button" title="Emoji support is coming soon" aria-label="Emoji support coming soon"><Icon name="smile" size={18} /></button><button className="send-button" type="button" onClick={() => void sendMessage()} disabled={!messageDraft.trim() || !selectedMember || sendingMessage}>{sendingMessage ? "Sending…" : "Send"} <Icon name="send" size={15} /></button></div></div></form>
                  </div>
                </section>
              ) : (
                <section className="people-panel"><div className="people-panel-heading"><div><h2>People on this trip</h2><p>Manage members, aliases, and simulated invitations.</p></div><button className="primary-button compact" type="button" onClick={() => setModal("manage-people")}><Icon name="plus" size={16} /> Add a person</button></div><MemberList group={selectedGroup} onAccept={acceptInvite} onEdit={updateMember} /></section>
              )}
            </section>

            <aside className="details-column">
              <section className="side-card trip-details-card"><div className="side-card-title"><div><span className="card-icon green"><Icon name="calendar" size={17} /></span><h2>Trip details</h2></div></div><p className="detail-trip-name">{selectedGroup.name}</p><div className="date-range"><div><span>STARTS</span><strong>{new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" }).format(new Date(`${selectedGroup.startDate}T12:00:00`))}</strong></div><Icon name="arrow" size={17} /><div><span>ENDS</span><strong>{new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" }).format(new Date(`${selectedGroup.endDate}T12:00:00`))}</strong></div></div><div className="trip-progress"><div className="progress-track"><span /></div><div className="progress-caption"><span>Getting ready</span><span>{Math.max(1, Math.ceil((new Date(`${selectedGroup.startDate}T12:00:00`).getTime() - Date.now()) / 86_400_000))} days to go</span></div></div></section>

              <section className="side-card members-card"><div className="side-card-title"><div><span className="card-icon peach"><Icon name="users" size={17} /></span><h2>People</h2><span className="side-count">{selectedGroup.members.length}</span></div><button className="text-button" type="button" onClick={() => setActiveView("people")}>View all</button></div><div className="mini-member-list">{selectedGroup.members.slice(0, 4).map((member, index) => <div className="mini-member" key={member.id}><Avatar name={member.displayName} index={index} /><span className="mini-member-name"><strong>{member.displayName}</strong><small>{member.status === "ACTIVE" ? (member.aliases[0] ? `aka ${member.aliases[0]}` : "Active member") : "Invite pending"}</small></span>{member.status === "ACTIVE" ? <span className="online-dot" /> : <span className="pending-dot" />}</div>)}</div><button className="add-member-link" type="button" onClick={() => setModal("manage-people")}><Icon name="plus" size={15} /> Add someone to the trip</button></section>

              <section className="gentle-note"><span className="note-leaf"><Icon name="leaf" size={18} /></span><p><strong>Good trips, clear splits.</strong><br />A shared place for every plan and expense.</p></section>
            </aside>
          </div>
        ) : (
          <div className="no-groups"><div className="no-groups-art"><Icon name="leaf" size={34} /></div><p className="eyebrow">A little more together</p><h1>Make room for the good stuff.</h1><p>Create a trip, invite your people, and keep the little details in one place.</p><button className="primary-button" type="button" onClick={() => setModal("create-group")}><Icon name="plus" size={17} /> Create your first trip</button></div>
        )}
      </section>

      {notice && <div className="toast" role="status"><span><Icon name="check" size={16} /></span>{notice}<button type="button" className="toast-close" onClick={() => setNotice("")} aria-label="Dismiss"><Icon name="close" size={14} /></button></div>}

      {modal === "create-group" && <Modal title="Plan something together." subtitle="Start with the basics. You can add people and details later." onClose={() => { setModal(null); setNotice(""); }}><form className="modal-form" onSubmit={createGroup}><label>Trip name<input name="name" placeholder="e.g. A long weekend in Jaipur" required autoFocus /></label><div className="form-row"><label>Starts<input type="date" name="startDate" required /></label><label>Ends<input type="date" name="endDate" required /></label></div><label>Who’s coming?<textarea name="members" placeholder={'Add names, separated by commas\nMaya, Rahul, Neha'} rows={3} required /></label><p className="form-note"><Icon name="spark" size={15} /> These are demo members for your shared group.</p><div className="modal-actions"><button className="plain-button" type="button" onClick={() => setModal(null)}>Cancel</button><button className="primary-button" type="submit">Create trip <Icon name="arrow" size={16} /></button></div></form></Modal>}

      {modal === "create-expense" && selectedGroup && <Modal title="Add an expense proposal." subtitle="Split it equally and send it to the payer for approval." onClose={() => { setModal(null); setNotice(""); }}><form className="modal-form" onSubmit={createExpense}><label>What was it for?<input name="title" placeholder="e.g. Dinner at the beach" required autoFocus maxLength={140} /></label><label>Total amount (₹)<input name="amount" type="number" inputMode="decimal" min="0.01" step="0.01" placeholder="0.00" required /></label><label>Expense date<input name="expenseDate" type="date" min={selectedGroup.startDate} max={selectedGroup.endDate} defaultValue={selectedGroup.startDate} required /></label><label>Paid by<select name="payerMemberId" defaultValue={selectedMember?.id ?? ""} required>{activeMembers.map((member) => <option key={member.id} value={member.id}>{member.displayName}</option>)}</select></label><fieldset className="expense-participant-fieldset"><legend>Split equally between</legend>{activeMembers.map((member) => <label className="expense-participant-option" key={member.id}><input type="checkbox" name="participantMemberIds" value={member.id} defaultChecked /><span>{member.displayName}</span></label>)}</fieldset><p className="form-note"><Icon name="spark" size={15} /> The payer must approve before this enters the confirmed ledger.</p><div className="modal-actions"><button className="plain-button" type="button" onClick={() => setModal(null)}>Cancel</button><button className="primary-button" type="submit">Send for approval <Icon name="arrow" size={16} /></button></div></form></Modal>}

      {modal === "manage-people" && selectedGroup && <Modal title="Your people, your trip." subtitle="Manage the simulated members in this group." onClose={() => { setModal(null); setNotice(""); }}><div className="manage-list"><MemberList group={selectedGroup} onAccept={acceptInvite} onEdit={updateMember} /></div><form className="modal-add-member" onSubmit={addMember}><p className="form-section-label">ADD SOMEONE</p><label>Name<input name="displayName" placeholder="Their display name" required /></label><label>Aliases <span className="optional-label">OPTIONAL</span><input name="aliases" placeholder="e.g. nickname, short name" /></label><label>Membership<select name="status" defaultValue="ACTIVE"><option value="ACTIVE">Active now</option><option value="INVITED">Invite pending</option></select></label><button className="primary-button full-button" type="submit"><Icon name="plus" size={16} /> Add person</button></form></Modal>}
    </main>
  );
}

function MemberList({ group, onAccept, onEdit }: { group: TripGroup; onAccept: (member: GroupMember) => void; onEdit: (memberId: string, updates: Partial<Pick<GroupMember, "displayName" | "aliases" | "status">>) => void }) {
  return <div className="member-list">{group.members.map((member, index) => <div className="member-row" key={member.id}><Avatar name={member.displayName} index={index} /><div className="member-row-copy"><strong>{member.displayName}</strong><span>{member.status === "ACTIVE" ? member.aliases.length ? `Also known as ${member.aliases.join(", ")}` : "Active member" : "Invitation pending"}</span></div>{member.status === "INVITED" ? <button className="accept-button" type="button" onClick={() => onAccept(member)}><Icon name="check" size={14} /> Accept</button> : <div className="member-row-actions"><button className="member-edit-button" type="button" onClick={() => { const displayName = window.prompt("Edit member name", member.displayName); if (displayName?.trim()) onEdit(member.id, { displayName: displayName.trim() }); }} aria-label={`Edit ${member.displayName}`} title="Edit display name"><Icon name="edit" size={15} /></button><button className="alias-edit-button" type="button" onClick={() => { const aliases = window.prompt("Edit aliases (separate with commas)", member.aliases.join(", ")); if (aliases !== null) onEdit(member.id, { aliases: [...new Set(aliases.split(",").map((alias) => alias.trim()).filter(Boolean))] }); }}>Aliases</button></div>}</div>)}</div>;
}
