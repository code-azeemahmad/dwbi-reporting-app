import type { IssuePriority, IssueStatus, RoleName } from "@/types/api";

export const STATUS_LABELS: Record<IssueStatus, string> = {
  submitted: "Submitted",
  under_review: "Under review",
  approved: "Approved",
  assigned: "Assigned",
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
  convenience_officer: "Convenience Officer",
  chairman: "Chairman",
  system_admin: "System Administrator",
  maintenance_staff: "Maintenance Staff",
};

/** Verb shown on the button that moves an issue into the given status. */
export const TRANSITION_ACTIONS: Record<IssueStatus, string> = {
  submitted: "Submit",
  under_review: "Start review",
  approved: "Approve",
  assigned: "Assign",
  in_progress: "Start work",
  resolved: "Mark resolved",
  closed: "Close issue",
  rejected: "Reject",
  duplicate: "Mark duplicate",
};

const REOPENABLE: IssueStatus[] = ["resolved", "closed"];

/** Resolved/closed back to under review: the reporter or a manager reopens it. */
export function isReopen(from: IssueStatus, to: IssueStatus): boolean {
  return REOPENABLE.includes(from) && to === "under_review";
}

/** Button verb for moving an issue from one status to another. */
export function transitionLabel(from: IssueStatus, to: IssueStatus): string {
  return isReopen(from, to) ? "Reopen" : TRANSITION_ACTIONS[to];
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
