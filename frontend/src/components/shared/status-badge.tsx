import { AlertTriangle } from "lucide-react";

import { PRIORITY_LABELS, STATUS_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { IssuePriority, IssueStatus } from "@/types/api";

const STATUS_STYLES: Record<IssueStatus, string> = {
  submitted: "bg-slate-100 text-slate-800 border-slate-200",
  under_review: "bg-amber-50 text-amber-900 border-amber-200",
  approved: "bg-sky-50 text-sky-900 border-sky-200",
  assigned: "bg-indigo-50 text-indigo-900 border-indigo-200",
  in_progress: "bg-blue-50 text-blue-900 border-blue-200",
  resolved: "bg-emerald-50 text-emerald-900 border-emerald-200",
  closed: "bg-zinc-100 text-zinc-700 border-zinc-200",
  rejected: "bg-red-50 text-red-900 border-red-200",
  duplicate: "bg-purple-50 text-purple-900 border-purple-200",
};

const PRIORITY_STYLES: Record<IssuePriority, string> = {
  low: "bg-zinc-50 text-zinc-700 border-zinc-200",
  medium: "bg-sky-50 text-sky-900 border-sky-200",
  high: "bg-orange-50 text-orange-900 border-orange-200",
  critical: "bg-red-600 text-white border-red-700",
};

const badgeBase =
  "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium whitespace-nowrap";

export function StatusBadge({ status }: { status: IssueStatus }) {
  return (
    <span className={cn(badgeBase, STATUS_STYLES[status])}>
      {STATUS_LABELS[status]}
    </span>
  );
}

export function PriorityBadge({ priority }: { priority: IssuePriority }) {
  return (
    <span className={cn(badgeBase, PRIORITY_STYLES[priority])}>
      {priority === "critical" && (
        <AlertTriangle aria-hidden className="size-3" />
      )}
      {PRIORITY_LABELS[priority]}
    </span>
  );
}

export function DelayedBadge() {
  return (
    <span
      className={cn(
        badgeBase,
        "border-orange-300 bg-orange-50 text-orange-900",
      )}
    >
      Delayed
    </span>
  );
}
