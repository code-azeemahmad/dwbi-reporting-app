import { PRIORITY_LABELS } from "@/lib/labels";
import { departmentsWith, hasRole } from "@/lib/roles";
import type { FilterChoices, Member } from "@/types/analytics";
import type { IssuePriority, Me } from "@/types/api";

export type TabId =
  | "overview"
  | "departments"
  | "classrooms"
  | "problems"
  | "performance"
  | "costs"
  | "explorer"
  | "monthly"
  | "pipeline";

export interface Tab {
  id: TabId;
  label: string;
}

const SHARED_TABS: Tab[] = [
  { id: "classrooms", label: "Classrooms" },
  { id: "problems", label: "Problems" },
  { id: "performance", label: "Performance" },
  { id: "costs", label: "Costs" },
  { id: "explorer", label: "Explorer" },
  { id: "monthly", label: "Monthly report" },
];
const OVERVIEW: Tab = { id: "overview", label: "Overview" };

/** Pages offered to a user. Presentation only: the API checks every request. */
export function tabsFor(me: Me | undefined): Tab[] {
  if (hasRole(me, "system_admin")) {
    return [
      OVERVIEW,
      { id: "departments", label: "Departments" },
      ...SHARED_TABS,
      { id: "pipeline", label: "Data pipeline" },
    ];
  }
  return hasRole(me, "chairman") ? [OVERVIEW, ...SHARED_TABS] : [];
}

const FILTER_KEYS = [
  "department_id",
  "date_from",
  "date_to",
  "building",
  "category_id",
  "priority",
  // Only the explorer can go down to one room, or keep to one kind of room.
  "room_id",
  "room_type",
] as const;

export type Filters = Partial<Record<(typeof FILTER_KEYS)[number], string>>;
export type StatePatch = Filters & {
  tab?: TabId;
  // The explorer's question, and the month of the report.
  measure?: string;
  rows?: string;
  columns?: string;
  view?: string;
  month?: string;
};

/** The page's whole state lives in the address, so a view can be bookmarked or sent. */
export function parseState(
  params: URLSearchParams,
  tabs: Tab[],
): { tab: TabId; filters: Filters } {
  const wanted = tabs.find((t) => t.id === params.get("tab"));
  const filters: Filters = {};
  for (const key of FILTER_KEYS) {
    const value = params.get(key);
    if (value) filters[key] = value;
  }
  return { tab: wanted?.id ?? "overview", filters };
}

/**
 * A link may name a department the chairman does not lead; show their own instead of an
 * error. The API refuses the other one in any case.
 */
export function withOwnDepartment(
  filters: Filters,
  me: Me | undefined,
): Filters {
  const { department_id, ...others } = filters;
  const allowed =
    !department_id ||
    hasRole(me, "system_admin") ||
    departmentsWith(me, "chairman").some((d) => d.id === department_id);
  return allowed ? filters : others;
}

export function patchParams(
  params: URLSearchParams,
  patch: StatePatch,
): URLSearchParams {
  const next = new URLSearchParams(params.toString());
  // Buildings belong to a department: an old choice would match nothing.
  if ("department_id" in patch) next.delete("building");
  // Its data may start later than the month that was open.
  if ("department_id" in patch) next.delete("month");
  if ("department_id" in patch || "building" in patch) next.delete("room_id");
  for (const [key, value] of Object.entries(patch)) {
    if (value) next.set(key, value);
    else next.delete(key);
  }
  return next;
}

export const PERIODS = {
  all: "All dates",
  "30d": "Last 30 days",
  "90d": "Last 90 days",
  year: "This year",
  custom: "Choose dates",
} as const;
export type Period = keyof typeof PERIODS;

const PERIOD_DAYS = { "30d": 30, "90d": 90 } as const;

/** Periods end on the day of the data: "last 30 days" must not include missing days. */
export function periodDates(
  period: Exclude<Period, "custom">,
  lastDate: string,
): Pick<Filters, "date_from" | "date_to"> {
  if (period === "all") return { date_from: undefined, date_to: undefined };
  if (period === "year")
    return { date_from: `${lastDate.slice(0, 4)}-01-01`, date_to: undefined };
  const start = new Date(`${lastDate}T00:00:00Z`);
  start.setUTCDate(start.getUTCDate() - PERIOD_DAYS[period] + 1);
  return { date_from: start.toISOString().slice(0, 10), date_to: undefined };
}

export function matchPeriod(filters: Filters, lastDate: string): Period {
  const presets = ["all", "30d", "90d", "year"] as const;
  return (
    presets.find((p) => {
      const dates = periodDates(p, lastDate);
      return (
        dates.date_from === filters.date_from &&
        dates.date_to === filters.date_to
      );
    }) ?? "custom"
  );
}

function labelOf(members: Member[], key: string): string {
  return members.find((m) => m.key === key)?.label ?? "Selected";
}

/** The active filters in words, for the printed page. */
export function describeFilters(
  filters: Filters,
  choices: Pick<FilterChoices, "categories" | "departments">,
  roomLabel?: string | null,
): string {
  const { date_from, date_to, building, category_id, priority } = filters;
  return [
    filters.department_id &&
      `Department: ${labelOf(choices.departments, filters.department_id)}`,
    date_from && `From: ${date_from}`,
    date_to && `To: ${date_to}`,
    building && `Building: ${building}`,
    filters.room_id && `Room: ${roomLabel ?? "Selected"}`,
    filters.room_type && `Room type: ${filters.room_type}`,
    category_id && `Problem: ${labelOf(choices.categories, category_id)}`,
    priority &&
      `Priority: ${PRIORITY_LABELS[priority as IssuePriority] ?? priority}`,
  ]
    .filter(Boolean)
    .join(" · ");
}
