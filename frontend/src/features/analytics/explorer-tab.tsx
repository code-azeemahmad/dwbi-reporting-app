"use client";

import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import type {
  ExploreResult,
  ExplorerModel,
  FilterChoices,
} from "@/types/analytics";

import {
  useExplore,
  useExploreCsv,
  useExplorerModel,
  type ExploreQuestion,
} from "./api";
import { BarList } from "./bar-list";
import { ChartCard, CsvContext, NothingMatches } from "./chart-card";
import { DataNotice } from "./data-notice";
import { asMatrix, asTable, cutNote } from "./explore-result";
import { Examples, Operations, QuestionFields } from "./explorer-controls";
import {
  companions,
  drillInto,
  parseExplorer,
  selectMember,
  type ExplorerState,
} from "./explorer-state";
import { formatValue } from "./format";
import { Heatmap } from "./heatmap";
import { PivotTable } from "./pivot-table";
import { ReportError } from "./report-error";
import { describeFilters, type Filters, type StatePatch } from "./state";
import { TimeChart } from "./time-charts";

const COMPANION_ROWS = 8;
// A chart names the table its CSV button downloads: the rows, then any columns.
const SEPARATOR = "/";

function titleOf({
  measure,
  row_dimension,
  column_dimension,
}: ExploreResult): string {
  const across = column_dimension
    ? ` and ${column_dimension.label.toLowerCase()}`
    : "";
  return `${measure.label} by ${row_dimension.label.toLowerCase()}${across}`;
}

function MainChart({
  result,
  view,
  onSelect,
}: {
  result: ExploreResult;
  view: ExplorerState["view"];
  onSelect?: (key: string) => void;
}) {
  const { measure, total, row_dimension, column_dimension } = result;
  const title = titleOf(result);
  const notes = [
    total !== null && `Overall: ${formatValue(total, measure.unit)}`,
    onSelect &&
      (row_dimension.drill_to
        ? `Select a ${row_dimension.label.toLowerCase()} to drill down`
        : `Select a ${row_dimension.label.toLowerCase()} to filter the page`),
  ].filter(Boolean);
  const shared = {
    title,
    description: notes.join(" · "),
    exportName: [row_dimension.name, column_dimension?.name]
      .filter(Boolean)
      .join(SEPARATOR),
  };
  if (view === "heatmap" && column_dimension)
    return (
      <Heatmap {...shared} matrix={asMatrix(result)} onSelectRow={onSelect} />
    );
  if (view === "line")
    return (
      <TimeChart
        {...shared}
        table={asTable(result, { words: false })}
        measures={[measure.name]}
        onSelect={onSelect}
      />
    );
  if (view === "bar")
    return (
      <BarList
        {...shared}
        table={asTable(result)}
        measure={measure.name}
        onSelect={onSelect}
      />
    );
  return (
    <ChartCard {...shared}>
      {result.rows.length === 0 ? (
        <NothingMatches />
      ) : (
        <PivotTable title={title} result={result} onSelectRow={onSelect} />
      )}
    </ChartCard>
  );
}

/** The same figure split another way. Selecting a member filters every chart. */
function Companion({
  question,
  update,
}: {
  question: ExploreQuestion;
  update: (patch: StatePatch) => void;
}) {
  const { data, error, refetch } = useExplore(question);
  if (error) return <ReportError error={error} onRetry={() => refetch()} />;
  if (!data) return <Skeleton className="h-64 rounded-xl" />;
  const { measure, row_dimension: rows } = data;
  const canSelect = selectMember(rows.name, "", {}) !== undefined;
  const onSelect = canSelect
    ? (key: string) =>
        update(selectMember(rows.name, key, question.filters) ?? {})
    : undefined;
  if (rows.is_time)
    return (
      <TimeChart
        title={titleOf(data)}
        table={asTable(data, { words: false })}
        measures={[measure.name]}
        exportName={rows.name}
        onSelect={onSelect}
      />
    );
  const table = asTable(data);
  return (
    <BarList
      title={titleOf(data)}
      description={
        table.rows.length > COMPANION_ROWS
          ? `The first ${COMPANION_ROWS} of ${data.row_count}`
          : undefined
      }
      table={{ ...table, rows: table.rows.slice(0, COMPANION_ROWS) }}
      measure={measure.name}
      exportName={rows.name}
      onSelect={onSelect}
    />
  );
}

function SqlPanel({ sql }: { sql: string[] }) {
  return (
    <details className="rounded-xl border bg-card px-4 py-2 shadow-xs print:hidden">
      <summary className="cursor-pointer py-2 rounded-sm font-medium outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50">
        Show SQL
      </summary>
      <p className="mt-2 text-sm text-muted-foreground">
        {sql.length > 1
          ? "One query for each business process; the answers are joined on the shared dimension (drill-across)."
          : "A star join: the fact table in the middle, joined to its dimensions."}{" "}
        Row-level security in the warehouse adds the department limit by itself.
      </p>
      {sql.map((query) => (
        <pre
          key={query}
          tabIndex={0}
          aria-label="SQL query"
          className="mt-3 max-h-96 overflow-auto rounded-lg break-words whitespace-pre-wrap bg-muted p-3 text-xs"
        >
          <code>{query}</code>
        </pre>
      ))}
    </details>
  );
}

function Explorer({
  model,
  params,
  filters,
  choices,
  update,
}: ExplorerTabProps & { model: ExplorerModel }) {
  const state = parseExplorer(params, model);
  const ask = (rows: string, columns?: string): ExploreQuestion => ({
    measure: state.measure,
    rows,
    columns,
    filters,
  });
  const { data, error, isPlaceholderData, refetch } = useExplore(
    ask(state.rows, state.columns),
  );
  const { mutate: download } = useExploreCsv();
  const canSelect = drillInto(state, model, "", filters) !== undefined;
  const note = data && cutNote(data);
  const active =
    choices && describeFilters(filters, choices, data?.room_label ?? null);
  return (
    <CsvContext
      value={(name) => {
        const [rows, columns] = name.split(SEPARATOR);
        download(ask(rows, columns));
      }}
    >
      <Examples update={update} />
      <QuestionFields state={state} model={model} update={update} />
      <Operations
        state={state}
        model={model}
        filters={filters}
        choices={choices}
        roomLabel={data?.room_label ?? null}
        update={update}
      />
      {error ? (
        <ReportError error={error} onRetry={() => refetch()} />
      ) : !data ? (
        <Loading />
      ) : (
        <div
          aria-busy={isPlaceholderData}
          className={cn(
            "space-y-4 sm:space-y-6",
            isPlaceholderData && "opacity-60 transition-opacity",
          )}
        >
          <DataNotice meta={data.meta} />
          {active && <p className="hidden text-sm print:block">{active}</p>}
          <MainChart
            result={data}
            // While a new question loads, the old answer keeps a chart that suits it.
            view={isPlaceholderData ? fallbackView(data, state) : state.view}
            onSelect={
              canSelect
                ? (key) => update(drillInto(state, model, key, filters) ?? {})
                : undefined
            }
          />
          {note && <p className="text-sm text-muted-foreground">{note}</p>}
          <div className="grid gap-4 sm:gap-6 xl:grid-cols-3">
            {companions(state, model, filters).map((rows) => (
              <Companion key={rows} question={ask(rows)} update={update} />
            ))}
          </div>
          {data.sql && <SqlPanel sql={data.sql} />}
        </div>
      )}
    </CsvContext>
  );
}

function fallbackView(
  data: ExploreResult,
  { view }: ExplorerState,
): ExplorerState["view"] {
  if (data.column_dimension) return view === "table" ? "table" : "heatmap";
  if (view === "heatmap") return "bar";
  return view === "line" && !data.row_dimension.is_time ? "bar" : view;
}

function Loading() {
  return (
    <div role="status" aria-label="Loading the explorer">
      <Skeleton className="h-96 rounded-xl" />
    </div>
  );
}

export interface ExplorerTabProps {
  params: URLSearchParams;
  filters: Filters;
  choices: FilterChoices | undefined;
  update: (patch: StatePatch) => void;
}

/** Any allowed measure by any allowed dimensions: the self-service part of the BI. */
export function ExplorerTab(props: ExplorerTabProps) {
  const { data: model, error, refetch } = useExplorerModel();
  if (error) return <ReportError error={error} onRetry={() => refetch()} />;
  if (!model) return <Loading />;
  return <Explorer {...props} model={model} />;
}
