import type {
  ExploreResult,
  ReportMatrix,
  ReportTable,
} from "@/types/analytics";

import { periodLabel } from "./format";

/** The rows as a table with one measure. Lines need raw period names; bars need words. */
export function asTable(
  result: ExploreResult,
  { words = true }: { words?: boolean } = {},
): ReportTable {
  const { row_dimension, measure } = result;
  const label = (name: string) =>
    words && row_dimension.is_time ? periodLabel(name) : name;
  return {
    dimension: row_dimension.label,
    measures: [measure],
    rows: result.rows.map((r) => ({
      key: r.key,
      label: label(r.label),
      values: { [measure.name]: r.total },
    })),
  };
}

export function asMatrix(result: ExploreResult): ReportMatrix {
  const { row_dimension, column_dimension, measure } = result;
  const name = (isTime: boolean | undefined, label: string) =>
    isTime ? periodLabel(label) : label;
  return {
    row_dimension: row_dimension.label,
    column_dimension: column_dimension?.label ?? "",
    measure,
    columns: result.columns.map((c) => ({
      key: c.key,
      label: name(column_dimension?.is_time, c.label),
    })),
    rows: result.rows.map((r) => ({
      key: r.key,
      label: name(row_dimension.is_time, r.label),
      values: r.values,
    })),
  };
}

/** Says what a long answer left out; undefined when everything is shown. */
export function cutNote(result: ExploreResult): string | undefined {
  const side = (
    shown: number,
    count: number,
    dimension: ExploreResult["column_dimension"],
    plural: string,
  ) =>
    shown < count
      ? `the ${dimension?.is_time ? "latest" : "first"} ${shown} of ${count} ${plural}`
      : undefined;
  const parts = [
    side(result.rows.length, result.row_count, result.row_dimension, "rows"),
    side(
      result.columns.length,
      result.column_count,
      result.column_dimension,
      "columns",
    ),
  ].filter(Boolean);
  if (parts.length === 0) return undefined;
  return `Showing ${parts.join(" and ")}. Totals cover everything; so does the CSV.`;
}
