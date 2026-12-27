import { AlertTriangle, Clock } from "lucide-react";

import { PRIORITY_LABELS, STATUS_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { HistoryStatus, IssuePriority } from "@/types/api";

/*
 * Colours come from semantic tone tokens (globals.css), never raw palette classes.
 * The text label always carries the meaning; colour only reinforces it.
 */
const STATUS_TONES: Record<HistoryStatus, string> = {
  submitted: "tone-neutral",
  under_review: "tone-warning",
  approved: "tone-info",
  assigned: "tone-progress",
  in_progress: "tone-progress",
  resolved: "tone-success",
  closed: "tone-muted",
  rejected: "tone-danger",
  duplicate: "tone-violet",
};

const PRIORITY_TONES: Record<IssuePriority, string> = {
  low: "tone-muted",
  medium: "tone-info",
  high: "tone-high",
  critical: "tone-critical",
};

const badgeBase =
  "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium whitespace-nowrap";

export function StatusBadge({ status }: { status: HistoryStatus }) {
  return (
    <span className={cn(badgeBase, STATUS_TONES[status])}>
      {status === "in_progress" && (
        <span aria-hidden className="size-1.5 rounded-full bg-current" />
      )}
      {STATUS_LABELS[status]}
    </span>
  );
}

export function PriorityBadge({ priority }: { priority: IssuePriority }) {
  return (
    <span className={cn(badgeBase, PRIORITY_TONES[priority])}>
      {priority === "critical" && (
        <AlertTriangle aria-hidden className="size-3" />
      )}
      {PRIORITY_LABELS[priority]}
    </span>
  );
}

export function DelayedBadge() {
  return (
    <span className={cn(badgeBase, "tone-high")}>
      <Clock aria-hidden className="size-3" />
      Delayed
    </span>
  );
}
