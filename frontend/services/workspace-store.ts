import type { TripGroup, WorkspaceData } from "@/types/domain";

// Frontend-first adapter. Replace with a FastAPI-backed implementation once
// the group, member, and message endpoints are available.
const STORAGE_KEY = "group-expense-agent.workspace.v1";
const DEMO_DATA_VERSION = 2;
const DEMO_MESSAGE_TIMES: Record<string, string> = {
  "message-1": "2026-12-01T03:35:00.000Z",
  "message-2": "2026-12-01T03:52:00.000Z",
  "message-3": "2026-12-01T04:11:00.000Z",
  "message-4": "2026-12-01T04:24:00.000Z",
};

function migrateWorkspace(workspace: WorkspaceData): WorkspaceData {
  if ((workspace.demoDataVersion ?? 0) >= DEMO_DATA_VERSION) return workspace;

  return {
    ...workspace,
    demoDataVersion: DEMO_DATA_VERSION,
    groups: workspace.groups.map((group) => group.id !== "trip-goa" ? group : {
      ...group,
      messages: group.messages.map((message) => {
        const createdAt = DEMO_MESSAGE_TIMES[message.id];
        return createdAt ? { ...message, createdAt } : message;
      }),
    }),
  };
}

export function createDemoWorkspace(): WorkspaceData {
  const members = [
    {
      id: "member-maya",
      displayName: "Maya Shah",
      aliases: ["May"],
      status: "ACTIVE" as const,
      createdAt: "2026-11-28T10:00:00.000Z",
    },
    {
      id: "member-rahul",
      displayName: "Rahul Mehta",
      aliases: ["Rahul"],
      status: "ACTIVE" as const,
      createdAt: "2026-11-28T10:05:00.000Z",
    },
    {
      id: "member-rohit",
      displayName: "Rohit Verma",
      aliases: ["Ro"],
      status: "ACTIVE" as const,
      createdAt: "2026-11-28T10:10:00.000Z",
    },
    {
      id: "member-neha",
      displayName: "Neha Kapoor",
      aliases: [],
      status: "INVITED" as const,
      createdAt: "2026-11-28T10:15:00.000Z",
    },
  ];

  const group: TripGroup = {
    id: "trip-goa",
    name: "Goa, before year ends",
    startDate: "2026-12-18",
    endDate: "2026-12-22",
    status: "ACTIVE",
    members,
    messages: [
      {
        id: "message-1",
        senderMemberId: "member-maya",
        content: "Okay team, it’s official. Four days in Goa 🌴",
        createdAt: "2026-12-01T03:35:00.000Z",
      },
      {
        id: "message-2",
        senderMemberId: "member-rahul",
        content: "I found a place near Anjuna. I’ll drop the link here tonight.",
        createdAt: "2026-12-01T03:52:00.000Z",
      },
      {
        id: "message-3",
        senderMemberId: "member-rohit",
        content: "Perfect. I’m in for the sunset drive too.",
        createdAt: "2026-12-01T04:11:00.000Z",
      },
      {
        id: "message-4",
        senderMemberId: "member-maya",
        content: "Neha, we’ve added you to the trip. Accept the invite when you get a chance!",
        createdAt: "2026-12-01T04:24:00.000Z",
      },
    ],
  };

  return {
    groups: [group],
    selectedGroupId: group.id,
    selectedMemberId: "member-maya",
    demoDataVersion: DEMO_DATA_VERSION,
  };
}

export function loadWorkspace(): WorkspaceData {
  if (typeof window === "undefined") return createDemoWorkspace();

  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved) return migrateWorkspace(JSON.parse(saved) as WorkspaceData);
  } catch {
    // Continue with demo data when storage is unavailable or malformed.
  }
  return createDemoWorkspace();
}

export function saveWorkspace(workspace: WorkspaceData): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(workspace));
  } catch {
    // Keep the current session usable if browser storage is blocked or full.
  }
}

export function createId(prefix: string): string {
  return `${prefix}-${globalThis.crypto?.randomUUID?.() ?? Date.now().toString(36)}`;
}
