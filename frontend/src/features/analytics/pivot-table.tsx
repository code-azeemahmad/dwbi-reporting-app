"use client";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ExploreResult } from "@/types/analytics";

import { asMatrix } from "./explore-result";
import { formatValue, PRINT_ZOOM, printZoom } from "./format";

const NUMBER =
  "text-right whitespace-nowrap tabular-nums print:whitespace-normal";

/** Rows by columns with totals on both sides, like a spreadsheet's pivot table. */
export function PivotTable({
  title,
  result,
  onSelectRow,
}: {
  title: string;
  result: ExploreResult;
  onSelectRow?: (key: string) => void;
}) {
  const { measure } = result;
  const { rows, columns, row_dimension } = asMatrix(result);
  const show = (value: number | null) => formatValue(value, measure.unit);
  // A backlog has no total over several days.
  const hasRowTotals =
    columns.length === 0 || result.rows.some((r) => r.total !== null);
  const hasFooter =
    result.total !== null || result.columns.some((c) => c.total !== null);
  return (
    <Table className={PRINT_ZOOM} style={printZoom(columns.length + 1)}>
      <caption className="sr-only">{title}</caption>
      <TableHeader>
        <TableRow>
          <TableHead scope="col" className="sticky left-0 z-10 bg-card">
            {row_dimension}
          </TableHead>
          {columns.map((c) => (
            <TableHead
              key={c.key ?? c.label}
              scope="col"
              className="text-right"
            >
              {c.label}
            </TableHead>
          ))}
          {hasRowTotals && (
            <TableHead scope="col" className="text-right font-semibold">
              {columns.length > 0 ? "Total" : measure.label}
            </TableHead>
          )}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row, i) => (
          <TableRow key={row.key ?? row.label}>
            <TableHead
              scope="row"
              className="sticky left-0 z-10 max-w-40 min-w-28 bg-card font-medium whitespace-normal sm:max-w-72"
            >
              {onSelectRow && row.key ? (
                <button
                  type="button"
                  onClick={() => row.key && onSelectRow(row.key)}
                  className="flex min-h-10 w-full items-center rounded-sm text-left text-primary mouse:min-h-0 underline-offset-4 outline-none hover:underline focus-visible:ring-[3px] focus-visible:ring-ring/50"
                >
                  {row.label}
                </button>
              ) : (
                row.label
              )}
            </TableHead>
            {row.values.map((value, c) => (
              <TableCell
                key={columns[c].key ?? columns[c].label}
                className={NUMBER}
              >
                {show(value)}
              </TableCell>
            ))}
            {hasRowTotals && (
              <TableCell
                className={
                  columns.length > 0 ? `${NUMBER} font-medium` : NUMBER
                }
              >
                {show(result.rows[i].total)}
              </TableCell>
            )}
          </TableRow>
        ))}
      </TableBody>
      {hasFooter && (
        <TableBody className="border-t-2 font-medium">
          <TableRow>
            <TableHead scope="row" className="sticky left-0 z-10 bg-card">
              Total
            </TableHead>
            {result.columns.map((c) => (
              <TableCell key={c.key ?? c.label} className={NUMBER}>
                {show(c.total)}
              </TableCell>
            ))}
            {hasRowTotals && (
              <TableCell className={NUMBER}>{show(result.total)}</TableCell>
            )}
          </TableRow>
        </TableBody>
      )}
    </Table>
  );
}
