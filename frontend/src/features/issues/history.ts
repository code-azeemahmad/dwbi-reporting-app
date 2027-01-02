import { PRIORITY_LABELS } from "@/lib/labels";
import type {
  IssueChange,
  IssuePriority,
  StatusHistoryEntry,
} from "@/types/api";

export type HistoryItem =
  | { kind: "status"; entry: StatusHistoryEntry }
  | { kind: "change"; entry: IssueChange };

/** Status changes and other tracked changes in one list, oldest first. */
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
  const { field, old_value, new_value } = change;
  switch (field) {
    case "category":
      return `Category changed from ${old_value} to ${new_value}`;
    case "officer":
      return old_value
        ? `Moved from ${old_value} to ${new_value}`
        : `Sent to ${new_value}`;
    case "workers":
      return old_value
        ? `Workers changed from ${old_value} to ${new_value}`
        : `Workers allocated: ${new_value}`;
    case "priority":
      return `Priority changed from ${priorityLabel(old_value)} to ${priorityLabel(new_value)}`;
  }
}
