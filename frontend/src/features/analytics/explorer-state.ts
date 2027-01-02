import type {
  DimensionInfo,
  ExplorerMeasure,
  ExplorerModel,
} from "@/types/analytics";

import { monthBounds } from "./format";
import type { Filters, StatePatch } from "./state";

export type View = "bar" | "line" | "heatmap" | "table";
export const VIEW_LABELS: Record<View, string> = {
  bar: "Bars",
  line: "Line",
  heatmap: "Heatmap",
  table: "Pivot table",
};

export interface ExplorerState {
  measure: string;
  rows: string;
  columns: string | undefined;
  view: View;
}

const DEFAULT_MEASURE = "issues";
const DEFAULT_ROWS = "category";

export function measureOf(model: ExplorerModel, name: string): ExplorerMeasure {
  return (
    model.measures.find((m) => m.name === name) ??
    model.measures.find((m) => m.name === DEFAULT_MEASURE) ??
    model.measures[0]
  );
}

export function dimensionOf(
  model: ExplorerModel,
  name: string,
): DimensionInfo | undefined {
  return model.dimensions.find((d) => d.name === name);
}

/** Charts that suit the question; the first is the one shown at the start. */
export function viewsFor(rowsAreTime: boolean, hasColumns: boolean): View[] {
  if (hasColumns) return ["heatmap", "table"];
  return rowsAreTime ? ["line", "bar", "table"] : ["bar", "table"];
}

/** Dimensions that can stand beside these rows. A backlog has one date: a week or a day. */
export function columnsFor(measure: ExplorerMeasure, rows: string): string[] {
  const { dimensions, needs } = measure;
  const dated = needs.includes(rows);
  return dimensions.filter(
    (d) =>
      d !== rows &&
      (needs.length === 0 || (dated ? !needs.includes(d) : needs.includes(d))),
  );
}

/** A question the API will accept, however old or mistyped the address is. */
export function parseExplorer(
  params: URLSearchParams,
  model: ExplorerModel,
): ExplorerState {
  const measure = measureOf(model, params.get("measure") ?? DEFAULT_MEASURE);
  const allowed = (name: string | null) =>
    name && measure.dimensions.includes(name) ? name : undefined;
  const rows =
    allowed(params.get("rows")) ??
    allowed(DEFAULT_ROWS) ??
    measure.dimensions[0];
  const { needs } = measure;
  let columns = columnsFor(measure, rows).find(
    (d) => d === params.get("columns"),
  );
  if (needs.length > 0 && ![rows, columns].some((d) => d && needs.includes(d)))
    columns = needs[0];
  const views = viewsFor(!!dimensionOf(model, rows)?.is_time, !!columns);
  const view = views.find((v) => v === params.get("view")) ?? views[0];
  return { measure: measure.name, rows, columns, view };
}

/** The filter that limits a page to one member; undefined where there is none. */
function filterFor(dimension: string, key: string): Filters | undefined {
  switch (dimension) {
    case "year":
      return { date_from: `${key}-01-01`, date_to: `${key}-12-31` };
    case "month":
      return monthBounds(key);
    case "day":
      return { date_from: key, date_to: key };
    case "department":
      return { department_id: key };
    case "building":
      return { building: key };
    case "room":
      return { room_id: key };
    case "room_type":
      return { room_type: key };
    case "category":
      return { category_id: key };
    case "priority":
      return { priority: key };
    default:
      return undefined;
  }
}

const later = (a: string | undefined, b: string) => (a && a > b ? a : b);
const earlier = (a: string | undefined, b: string) => (a && a < b ? a : b);

/**
 * Limit the whole page to one member (cross-filtering). A period stays within the dates
 * already chosen, so the page shows exactly what the selected point stood for.
 */
export function selectMember(
  dimension: string,
  key: string,
  filters: Filters,
): Filters | undefined {
  const filter = filterFor(dimension, key);
  if (!filter?.date_from || !filter.date_to) return filter;
  return {
    date_from: later(filters.date_from, filter.date_from),
    date_to: earlier(filters.date_to, filter.date_to),
  };
}

/** The next level below the rows, if the measure and the columns leave room for it. */
export function levelBelow(
  state: ExplorerState,
  model: ExplorerModel,
): DimensionInfo | undefined {
  const next = dimensionOf(model, state.rows)?.drill_to;
  if (!next || next === state.columns) return undefined;
  return measureOf(model, state.measure).dimensions.includes(next)
    ? dimensionOf(model, next)
    : undefined;
}

export function levelAbove(
  state: ExplorerState,
  model: ExplorerModel,
): DimensionInfo | undefined {
  const parent = model.dimensions.find((d) => d.drill_to === state.rows);
  if (!parent || parent.name === state.columns) return undefined;
  return measureOf(model, state.measure).dimensions.includes(parent.name)
    ? parent
    : undefined;
}

/** Drill down into one member: keep only it, and show the level below. */
export function drillInto(
  state: ExplorerState,
  model: ExplorerModel,
  key: string,
  filters: Filters,
): StatePatch | undefined {
  const filter = selectMember(state.rows, key, filters);
  if (!filter) return undefined;
  const next = levelBelow(state, model);
  return next ? { ...filter, rows: next.name } : filter;
}

function widerDates(parent: string, filters: Filters): StatePatch {
  const { date_from = "", date_to } = filters;
  const year = date_from.slice(0, 4);
  const wholeYear = { date_from: `${year}-01-01`, date_to: `${year}-12-31` };
  const matches = (range: Filters) =>
    range.date_from === date_from && range.date_to === date_to;
  // Only a range that a drill-down made is widened; the reader's own dates stay.
  if (parent === "month")
    return date_from && matches(monthBounds(date_from.slice(0, 7)))
      ? wholeYear
      : {};
  return matches(wholeYear) ? { date_from: undefined, date_to: undefined } : {};
}

/** The opposite of drilling down: one level up, without the member that was chosen. */
export function rollUp(
  state: ExplorerState,
  model: ExplorerModel,
  filters: Filters,
): StatePatch | undefined {
  const parent = levelAbove(state, model);
  if (!parent) return undefined;
  if (parent.is_time)
    return { rows: parent.name, ...widerDates(parent.name, filters) };
  return parent.name === "building"
    ? { rows: parent.name, building: undefined }
    : { rows: parent.name, department_id: undefined };
}

/** In OLAP terms: one fixed dimension is a slice of the cube, several are a dice. */
export function sliceOrDice(filters: Filters): "Slice" | "Dice" | undefined {
  const { date_from, date_to, ...others } = filters;
  const fixed = [date_from ?? date_to, ...Object.values(others)].filter(
    Boolean,
  ).length;
  if (fixed === 0) return undefined;
  return fixed === 1 ? "Slice" : "Dice";
}

const COMPANIONS = [
  "month",
  "category",
  "department",
  "building",
  "priority",
  "vendor",
];
const COMPANIONS_SHOWN = 3;

/** Other ways to split the same figure, shown beside it and filtering it. */
export function companions(
  state: ExplorerState,
  model: ExplorerModel,
  filters: Filters,
): string[] {
  const measure = measureOf(model, state.measure);
  const { category_id, department_id, building, room_id, priority } = filters;
  // These would show a single bar.
  const fixed = [
    category_id && "category",
    department_id && "department",
    (building || room_id) && "building",
    room_id && "department",
    priority && "priority",
  ];
  const names = measure.needs.length > 0 ? measure.needs : COMPANIONS;
  return names
    .filter(
      (d) =>
        measure.dimensions.includes(d) &&
        d !== state.rows &&
        d !== state.columns &&
        !fixed.includes(d),
    )
    .slice(0, COMPANIONS_SHOWN);
}
