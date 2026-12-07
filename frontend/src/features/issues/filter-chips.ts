import { PRIORITY_LABELS, STATUS_LABELS } from "@/lib/labels";

import type { IssueQuery } from "./api";

export type QueryPatch = Record<string, string | string[] | null>;

export interface FilterChip {
  key: string;
  label: string;
  /** The URL change that removes just this filter. */
  remove: QueryPatch;
}

/** Every filter key the "Clear all" action resets (search included). */
export const CLEARABLE_FILTERS: QueryPatch = {
  status: null,
  priority: null,
  category_id: null,
  q: null,
  delayed: null,
};

/**
 * One removable chip per active filter, so users can see what narrows the list and
 * undo any single part of it (recognition over recall, user control).
 */
export function activeFilterChips(
  query: IssueQuery,
  categoryName: (id: string) => string | undefined,
): FilterChip[] {
  const chips: FilterChip[] = [];
  if (query.q) {
    chips.push({
      key: "q",
      label: `Search: “${query.q}”`,
      remove: { q: null },
    });
  }
  const statuses = query.status ?? [];
  for (const status of statuses) {
    chips.push({
      key: `status-${status}`,
      label: `Status: ${STATUS_LABELS[status] ?? status}`,
      remove: { status: statuses.filter((s) => s !== status) },
    });
  }
  const priorities = query.priority ?? [];
  for (const priority of priorities) {
    chips.push({
      key: `priority-${priority}`,
      label: `Priority: ${PRIORITY_LABELS[priority] ?? priority}`,
      remove: { priority: priorities.filter((p) => p !== priority) },
    });
  }
  if (query.category_id) {
    chips.push({
      key: "category",
      label: `Category: ${categoryName(query.category_id) ?? "Selected"}`,
      remove: { category_id: null },
    });
  }
  if (query.delayed) {
    chips.push({
      key: "delayed",
      label: "Delayed only",
      remove: { delayed: null },
    });
  }
  return chips;
}
