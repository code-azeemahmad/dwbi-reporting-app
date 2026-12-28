import { PRIORITY_LABELS } from "@/lib/labels";
import type {
  IssueChange,
  IssuePriority,
  StatusHistoryEntry,
} from "@/types/api";

export type HistoryItem =
  | { kind: "status"; entry: StatusHistoryEntry }
  | { kind: "change"; entry: IssueChange };

/** Status changes and priority or category changes in one list, oldest first. */
export function mergeHistory(
  statuses: StatusHistoryEntry[],
  changes: IssueChange[],
): HistoryItem[] {
  const items: HistoryItem[] = [
    ...statuses.map((entry) => ({ kind: "status" as const, entry })),
    ...changes.map((entry) => ({ kind: "change" as const, entry })),
  ];
  return items.toSorted(
    (a, b) => Date.parse(a.entry.created_at) - Date.parse(b.entry.created_at),
  );
}

const priorityLabel = (value: string) =>
  PRIORITY_LABELS[value as IssuePriority] ?? value;

export function describeChange(change: IssueChange): string {
  if (change.field === "category")
    return `Category changed from ${change.old_value} to ${change.new_value}`;
  return `Priority changed from ${priorityLabel(change.old_value)} to ${priorityLabel(change.new_value)}`;
}
