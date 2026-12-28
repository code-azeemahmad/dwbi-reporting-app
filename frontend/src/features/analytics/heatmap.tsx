"use client";

import { ScrollArea } from "@/components/ui/scroll-area";
import { formatMonth } from "@/lib/labels";
import type { MeasureInfo, ReportMatrix } from "@/types/analytics";

import { ChartCard, NothingMatches } from "./chart-card";
import { formatValue, HEAT_STEPS, heatStep } from "./format";

const MONTH_KEY = /^\d{4}-\d{2}$/;
// Pixels: a card on portrait A4, the row headings, and one narrow column.
const PRINT_WIDTH = 640;
const ROW_WIDTH = 130;
const COLUMN_WIDTH = 48;

function ScaleLegend({ max, measure }: { max: number; measure: MeasureInfo }) {
  const least = measure.unit === "count" ? 1 : 0;
  return (
    <div
      aria-hidden
      className="mt-3 flex items-center gap-2 text-xs text-muted-foreground"
    >
      <span>
        {measure.label}: {formatValue(least, measure.unit)}
      </span>
      <span className="flex gap-0.5">
        {HEAT_STEPS.map((s) => (
          <span
            key={s.background}
            className="h-3 w-5 rounded-xs print:[print-color-adjust:exact]"
            style={{ backgroundColor: s.background }}
          />
        ))}
      </span>
      <span>{formatValue(max, measure.unit, { short: true })}</span>
    </div>
  );
}

function RowHeading({
  row,
  onSelect,
}: {
  row: ReportMatrix["rows"][number];
  onSelect?: (key: string) => void;
}) {
  const { key, label } = row;
  if (!onSelect || !key) return label;
  return (
    <button
      type="button"
      onClick={() => onSelect(key)}
      className="flex min-h-10 w-full items-center rounded-sm text-left text-primary mouse:min-h-0 underline-offset-4 outline-none hover:underline focus-visible:ring-[3px] focus-visible:ring-ring/50"
    >
      {label}
    </button>
  );
}

/** Two dimensions at once: a real table whose cells are shaded by size, numbers visible. */
export function Heatmap({
  title,
  description,
  matrix,
  exportName,
  onSelectRow,
  className,
}: {
  title: string;
  description?: string;
  matrix: ReportMatrix;
  exportName?: string;
  onSelectRow?: (key: string) => void;
  className?: string;
}) {
  const { columns, rows, measure } = matrix;
  const max = Math.max(0, ...rows.flatMap((r) => r.values.map((v) => v ?? 0)));
  const heading = (label: string) =>
    MONTH_KEY.test(label) ? formatMonth(label) : label;
  return (
    <ChartCard
      title={title}
      description={description}
      exportName={exportName}
      className={className}
    >
      {rows.length === 0 ? (
        <NothingMatches />
      ) : (
        <>
          <ScrollArea
            leftShadow={false}
            role="region"
            aria-label={`${title}, scrollable table`}
            tabIndex={0}
            className="rounded-md outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
          >
            <table
              // Shrinks many columns (months) to the width of a printed page.
              style={
                {
                  "--print-zoom": Math.min(
                    1,
                    PRINT_WIDTH / (ROW_WIDTH + columns.length * COLUMN_WIDTH),
                  ),
                } as React.CSSProperties
              }
              className="w-full border-separate border-spacing-0.5 text-sm print:[zoom:var(--print-zoom)]"
            >
              <caption className="sr-only">{title}</caption>
              <thead>
                <tr>
                  <th
                    scope="col"
                    className="sticky left-0 z-10 bg-card pr-3 pb-1 text-left align-bottom font-medium text-muted-foreground"
                  >
                    {matrix.row_dimension}
                  </th>
                  {columns.map((c) => (
                    <th
                      key={c.key ?? c.label}
                      scope="col"
                      className="min-w-11 px-0.5 pb-1 text-center align-bottom text-xs font-medium text-muted-foreground"
                    >
                      {heading(c.label)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.key ?? row.label}>
                    <th
                      scope="row"
                      className="sticky left-0 z-10 max-w-36 min-w-28 bg-card pr-3 text-left font-normal sm:max-w-64"
                    >
                      <RowHeading row={row} onSelect={onSelectRow} />
                    </th>
                    {row.values.map((value, i) => {
                      const step = heatStep(value, max);
                      const style =
                        step === null ? undefined : HEAT_STEPS[step];
                      return (
                        <td
                          key={columns[i].key ?? columns[i].label}
                          title={`${row.label}, ${heading(columns[i].label)}: ${formatValue(value, measure.unit)} ${measure.label.toLowerCase()}`}
                          className="h-9 rounded-xs text-center text-muted-foreground tabular-nums print:[print-color-adjust:exact]"
                          style={
                            style && {
                              backgroundColor: style.background,
                              color: style.ink,
                            }
                          }
                        >
                          {formatValue(value, measure.unit, { short: true })}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollArea>
          {max > 1 && <ScaleLegend max={max} measure={measure} />}
        </>
      )}
    </ChartCard>
  );
}
