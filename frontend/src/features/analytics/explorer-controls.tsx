"use client";

import { ArrowDownRight, ArrowUpLeft, Link2, Repeat2, X } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { ExplorerModel, FilterChoices } from "@/types/analytics";

import {
  columnsFor,
  dimensionOf,
  levelAbove,
  levelBelow,
  measureOf,
  rollUp,
  sliceOrDice,
  VIEW_LABELS,
  viewsFor,
  type ExplorerState,
} from "./explorer-state";
import { SelectField } from "./filter-bar";
import { describeFilters, type Filters, type StatePatch } from "./state";

interface ControlProps {
  state: ExplorerState;
  model: ExplorerModel;
  update: (patch: StatePatch) => void;
}

/** Questions to start from; each uses the current filters. */
const EXAMPLES: { text: string; patch: StatePatch }[] = [
  {
    text: "Which problems belong to a season?",
    patch: { measure: "issues", rows: "category", columns: "season" },
  },
  {
    text: "Are urgent issues fixed on time?",
    patch: { measure: "on_time_pct", rows: "priority" },
  },
  {
    text: "Who is paid for which repairs?",
    patch: { measure: "repair_cost", rows: "vendor", columns: "category" },
  },
  {
    text: "How does the backlog move?",
    patch: { measure: "open_at_date", rows: "week" },
  },
];

export function Examples({ update }: Pick<ControlProps, "update">) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm print:hidden">
      <span className="text-muted-foreground">Try:</span>
      {EXAMPLES.map(({ text, patch }) => (
        <Button
          key={text}
          variant="outline"
          size="sm"
          className="h-auto min-h-10 whitespace-normal mouse:h-auto mouse:min-h-8"
          onClick={() =>
            update({ columns: undefined, view: undefined, ...patch })
          }
        >
          {text}
        </Button>
      ))}
    </div>
  );
}

/** What to measure, how to split it, and how to draw it. */
export function QuestionFields({ state, model, update }: ControlProps) {
  const measure = measureOf(model, state.measure);
  const dimensions = measure.dimensions.map((name) => ({
    value: name,
    label: dimensionOf(model, name)?.label ?? name,
  }));
  const views = viewsFor(
    !!dimensionOf(model, state.rows)?.is_time,
    !!state.columns,
  );
  // A backlog always needs a date on one side.
  const columnsRequired =
    measure.needs.length > 0 && !measure.needs.includes(state.rows);
  const columns = columnsFor(measure, state.rows).map((name) => ({
    value: name,
    label: dimensionOf(model, name)?.label ?? name,
  }));
  return (
    <div
      role="group"
      aria-label="Question"
      className="grid grid-cols-2 items-end gap-3 rounded-xl border bg-card p-3 shadow-xs sm:p-4 lg:grid-cols-4 print:hidden"
    >
      <SelectField
        id="explorer-measure"
        label="Measure"
        value={state.measure}
        options={model.measures.map((m) => ({ value: m.name, label: m.label }))}
        onChange={(name) => update({ measure: name, view: undefined })}
      />
      <SelectField
        id="explorer-rows"
        label="Split by (rows)"
        value={state.rows}
        options={dimensions}
        onChange={(rows) => update({ rows, view: undefined })}
      />
      <SelectField
        id="explorer-columns"
        label="And by (columns)"
        all={columnsRequired ? undefined : "Nothing"}
        value={state.columns}
        options={columns}
        onChange={(name) => update({ columns: name, view: undefined })}
      />
      <SelectField
        id="explorer-view"
        label="Show as"
        value={state.view}
        options={views.map((v) => ({ value: v, label: VIEW_LABELS[v] }))}
        onChange={(view) => update({ view })}
      />
      <p className="col-span-full text-sm text-muted-foreground">
        {measure.description}.
      </p>
    </div>
  );
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(window.location.href);
    toast.success("Link copied. It opens this view for people with access.");
  } catch {
    toast.error("The link could not be copied. Copy it from the address bar.");
  }
}

/** The OLAP operations by their names, with what each does to this view. */
export function Operations({
  state,
  model,
  filters,
  choices,
  roomLabel,
  update,
}: ControlProps & {
  filters: Filters;
  choices: FilterChoices | undefined;
  roomLabel: string | null;
}) {
  const up = levelAbove(state, model);
  const down = levelBelow(state, model);
  const { columns } = state;
  const canPivot =
    !!columns && columns !== state.rows && !!dimensionOf(model, columns);
  const operation = sliceOrDice(filters);
  return (
    <div
      role="group"
      aria-label="OLAP operations"
      className="flex flex-wrap items-center gap-2 print:hidden"
    >
      <Button
        variant="outline"
        size="sm"
        disabled={!up}
        onClick={() => update(rollUp(state, model, filters) ?? {})}
      >
        <ArrowUpLeft aria-hidden /> Roll up
        {up && ` to ${up.label.toLowerCase()}`}
      </Button>
      <Button
        variant="outline"
        size="sm"
        disabled={!down}
        onClick={() => update({ rows: down?.name })}
      >
        <ArrowDownRight aria-hidden /> Drill down
        {down && ` to ${down.label.toLowerCase()}`}
      </Button>
      <Button
        variant="outline"
        size="sm"
        disabled={!canPivot}
        title="Swap rows and columns"
        onClick={() => update({ rows: columns, columns: state.rows })}
      >
        <Repeat2 aria-hidden /> Pivot
      </Button>
      <Button variant="ghost" size="sm" onClick={() => void copyLink()}>
        <Link2 aria-hidden /> Copy link
      </Button>
      {operation && choices && (
        <p className="flex min-w-0 flex-wrap items-center gap-2 text-sm">
          <Badge variant="outline">{operation}</Badge>
          <span className="min-w-0 break-words text-muted-foreground">
            {describeFilters(filters, choices, roomLabel)}
          </span>
        </p>
      )}
      {filters.room_id && (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => update({ room_id: undefined })}
        >
          <X aria-hidden /> All rooms
        </Button>
      )}
      {filters.room_type && (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => update({ room_type: undefined })}
        >
          <X aria-hidden /> All room types
        </Button>
      )}
    </div>
  );
}
