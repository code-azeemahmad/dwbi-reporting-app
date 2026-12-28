"use client";

import { ChevronRight } from "lucide-react";

import type { MeasureInfo, ReportTable, TableRow } from "@/types/analytics";

import { ChartCard, NothingMatches } from "./chart-card";
import { formatValue } from "./format";

const FULL_PERCENT = 100;

/** Bars start at zero. Percentages share a 0–100 scale; others end at the largest value. */
function scaleMax(rows: TableRow[], measure: MeasureInfo): number {
  if (measure.unit === "percent") return FULL_PERCENT;
  return Math.max(...rows.map((r) => r.values[measure.name] ?? 0), 0);
}

function Bar({
  row,
  measure,
  max,
  detail,
}: {
  row: TableRow;
  measure: MeasureInfo;
  max: number;
  detail?: string;
}) {
  const value = row.values[measure.name];
  const width = max > 0 ? ((value ?? 0) / max) * FULL_PERCENT : 0;
  return (
    <>
      <span className="flex items-baseline justify-between gap-3 text-sm">
        <span className="min-w-0 break-words">{row.label}</span>
        <span className="shrink-0 text-right font-medium tabular-nums">
          {formatValue(value, measure.unit, { short: true })}
          {detail && (
            <span className="ml-1.5 font-normal text-muted-foreground max-sm:ml-0 max-sm:block max-sm:text-xs">
              {detail}
            </span>
          )}
        </span>
      </span>
      <span aria-hidden className="mt-1 block h-2.5">
        <span
          className="block h-full rounded-r bg-[#257de0] print:[print-color-adjust:exact]"
          style={{ width: `${width}%` }}
        />
      </span>
    </>
  );
}

/** Every measure of a row in words, shown on hover. */
function summary(row: TableRow, measures: MeasureInfo[]): string {
  const parts = measures.map(
    (m) => `${m.label}: ${formatValue(row.values[m.name], m.unit)}`,
  );
  return [row.label, ...parts].join("\n");
}

/**
 * Ranked horizontal bars with the value beside each label. Plain HTML, so long names
 * wrap, the page prints well, and a bar can open the page for that member.
 */
export function BarList({
  title,
  description,
  table,
  measure: measureName,
  detail: detailName,
  exportName,
  onSelect,
  className,
}: {
  title: string;
  description?: string;
  table: ReportTable;
  measure: string;
  /** A second measure written after the value, e.g. "3 open". */
  detail?: string;
  exportName?: string;
  onSelect?: (key: string) => void;
  className?: string;
}) {
  const measure = table.measures.find((m) => m.name === measureName);
  const detail = table.measures.find((m) => m.name === detailName);
  const rows = table.rows;
  if (!measure) return null;
  const max = scaleMax(rows, measure);
  const detailText = (row: TableRow) =>
    detail &&
    `${formatValue(row.values[detail.name], detail.unit, { short: true })} ${detail.label.toLowerCase()}`;
  return (
    <ChartCard
      title={title}
      description={description}
      table={table}
      exportName={exportName}
      className={className}
    >
      {rows.length === 0 ? (
        <NothingMatches />
      ) : (
        <ol className="space-y-1">
          {rows.map((row) => {
            const bar = (
              <Bar
                row={row}
                measure={measure}
                max={max}
                detail={detailText(row)}
              />
            );
            const { key } = row;
            return (
              <li
                key={key ?? row.label}
                title={summary(row, table.measures)}
                className="rounded-md hover:bg-muted/60"
              >
                {onSelect && key ? (
                  <button
                    type="button"
                    onClick={() => onSelect(key)}
                    className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
                  >
                    <span className="block min-w-0 flex-1">{bar}</span>
                    <ChevronRight
                      aria-hidden
                      className="size-4 shrink-0 text-muted-foreground print:hidden"
                    />
                  </button>
                ) : (
                  <div className="px-2 py-1.5">{bar}</div>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </ChartCard>
  );
}
