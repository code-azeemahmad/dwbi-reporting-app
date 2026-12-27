"use client";

import { Download } from "lucide-react";
import { createContext, useContext, useId, useState } from "react";

import { SectionCard } from "@/components/shared/section-card";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ReportTable } from "@/types/analytics";

import { formatValue, PRINT_ZOOM, printZoom } from "./format";

/** Starts a CSV download of a table by its name; set once by the page. */
export const CsvContext = createContext<((table: string) => void) | null>(null);

export function DataTable({
  caption,
  table,
}: {
  caption: string;
  table: ReportTable;
}) {
  return (
    <Table className={PRINT_ZOOM} style={printZoom(table.measures.length)}>
      <caption className="sr-only">{caption}</caption>
      <TableHeader>
        <TableRow>
          <TableHead scope="col">{table.dimension}</TableHead>
          {table.measures.map((m) => (
            <TableHead
              key={m.name}
              scope="col"
              className="text-right"
              title={m.description}
            >
              {m.label}
            </TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {table.rows.map((row) => (
          <TableRow key={row.key ?? row.label}>
            <TableCell className="min-w-40 font-medium">{row.label}</TableCell>
            {table.measures.map((m) => (
              <TableCell key={m.name} className="text-right tabular-nums">
                {formatValue(row.values[m.name], m.unit)}
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export function NothingMatches() {
  return (
    <p className="rounded-lg bg-muted/60 px-4 py-10 text-center text-sm text-muted-foreground">
      Nothing matches these filters.
    </p>
  );
}

/** A titled chart with its table view and, when it has an export, a CSV download. */
export function ChartCard({
  title,
  description,
  table,
  exportName,
  className,
  children,
}: {
  title: string;
  description?: string;
  /** The same data as a table; left out when the chart already is one. */
  table?: ReportTable;
  exportName?: string;
  className?: string;
  children: React.ReactNode;
}) {
  const [showTable, setShowTable] = useState(false);
  const download = useContext(CsvContext);
  const bodyId = useId();
  return (
    <SectionCard
      title={title}
      description={description}
      className={`min-w-0 print:break-inside-avoid ${className ?? ""}`}
      action={
        <div className="flex gap-1 print:hidden">
          {table && table.rows.length > 0 && (
            <Button
              variant="ghost"
              size="sm"
              aria-expanded={showTable}
              aria-controls={bodyId}
              onClick={() => setShowTable((v) => !v)}
            >
              {showTable ? "Show chart" : "Show table"}
            </Button>
          )}
          {exportName && download && (
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Download ${title} as CSV`}
              onClick={() => download(exportName)}
            >
              <Download aria-hidden /> CSV
            </Button>
          )}
        </div>
      }
    >
      <div id={bodyId} className="min-w-0">
        {showTable && table ? (
          <DataTable caption={title} table={table} />
        ) : (
          children
        )}
      </div>
    </SectionCard>
  );
}
