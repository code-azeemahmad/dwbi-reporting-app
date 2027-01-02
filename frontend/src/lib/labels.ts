import type { IssuePriority, IssueStatus, RoleName } from "@/types/api";

export const STATUS_LABELS: Record<IssueStatus, string> = {
  submitted: "Submitted",
  under_review: "Under review",
  approved: "Approved",
  assigned: "With maintenance",
  in_progress: "In progress",
  resolved: "Resolved",
  closed: "Closed",
  rejected: "Rejected",
  duplicate: "Duplicate",
};

export const STATUS_ORDER: IssueStatus[] = [
  "submitted",
  "under_review",
  "approved",
  "assigned",
  "in_progress",
  "resolved",
  "closed",
  "rejected",
  "duplicate",
];

/** "N4" reads "Room N4"; a number that is already a name ("Lab 1") stands alone. */
export function roomLabel(roomNumber: string): string {
  return roomNumber.includes(" ") ? roomNumber : `Room ${roomNumber}`;
}

export const PRIORITY_LABELS: Record<IssuePriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export const PRIORITIES: IssuePriority[] = [
  "low",
  "medium",
  "high",
  "critical",
];

export const ROLE_LABELS: Record<RoleName, string> = {
  teacher: "Teacher",
  chairman: "Chairman",
  system_admin: "System Administrator",
  maintenance_officer: "Maintenance Officer",
};

/** Verb shown on the button that moves an issue into the given status. */
export const TRANSITION_ACTIONS: Record<IssueStatus, string> = {
  submitted: "Submit",
  under_review: "Start review",
  approved: "Approve",
  assigned: "Send to maintenance",
  in_progress: "Start work",
  resolved: "Mark resolved",
  closed: "Close issue",
  rejected: "Reject",
  duplicate: "Mark duplicate",
};

const REOPENABLE: IssueStatus[] = ["resolved", "closed"];

/** Resolved/closed back to under review: the reporter or the chairman reopens it. */
export function isReopen(from: IssueStatus, to: IssueStatus): boolean {
  return REOPENABLE.includes(from) && to === "under_review";
}

/** Off the officer's desk before work started: returned, or taken back. */
export function isGiveBack(from: IssueStatus, to: IssueStatus): boolean {
  return from === "assigned" && to === "approved";
}

/** Button verb for moving an issue from one status to another. */
export function transitionLabel(
  from: IssueStatus,
  to: IssueStatus,
  asOfficer = false,
): string {
  if (isReopen(from, to)) return "Reopen";
  if (isGiveBack(from, to))
    return asOfficer ? "Return to chairman" : "Take back";
  if (from === "approved" && to === "in_progress")
    return "Start without maintenance";
  return TRANSITION_ACTIONS[to];
}

export function formatDateTime(iso: string): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(iso));
}

export function formatDate(iso: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
    new Date(iso),
  );
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** "2026-12" -> "Dec 2026" (UTC, so the label never shifts across time zones). */
export function formatMonth(yearMonth: string): string {
  const [year, month] = yearMonth.split("-").map(Number);
  if (!year || !month) return yearMonth;
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, 1)));
}
