"use client";

import { ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { IssueTable } from "@/components/issues/issue-table";
import { Button } from "@/components/ui/button";
import { BarList } from "@/features/analytics/bar-list";
import { ChartCard } from "@/features/analytics/chart-card";
import { DataNotice } from "@/features/analytics/data-notice";
import { asTable } from "@/features/analytics/explore-result";
import { PivotTable } from "@/features/analytics/pivot-table";
import { TimeChart } from "@/features/analytics/time-charts";
import type { ExploreResult } from "@/types/analytics";
import type { AnswerPart, AskResponse } from "@/types/assistant";

import { explorerLink } from "./explorer-link";

const BARS_SHOWN = 8;

function Comparison({ result }: { result: ExploreResult }) {
  const { measure, row_dimension: rows, column_dimension: columns } = result;
  const across = columns ? ` and ${columns.label.toLowerCase()}` : "";
  const title = `${measure.label} by ${rows.label.toLowerCase()}${across}`;
  if (columns)
    return (
      <ChartCard title={title}>
        <PivotTable title={title} result={result} />
      </ChartCard>
    );
  if (rows.is_time)
    return (
      <TimeChart
        title={title}
        table={asTable(result, { words: false })}
        measures={[measure.name]}
      />
    );
  const table = asTable(result);
  return (
    <BarList
      title={title}
      description={
        table.rows.length > BARS_SHOWN
          ? `The first ${BARS_SHOWN} of ${result.row_count}`
          : undefined
      }
      table={{ ...table, rows: table.rows.slice(0, BARS_SHOWN) }}
      measure={measure.name}
    />
  );
}

function Part({ part, compared }: { part: AnswerPart; compared: boolean }) {
  const { result, query, issues } = part;
  return (
    <div className="min-w-0 space-y-3">
      <p className="text-lg font-semibold break-words">{part.sentence}</p>
      <dl className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
        <dt className="text-muted-foreground">How I understood this:</dt>
        {part.understood.map(({ label, value }, i) => (
          <dd key={`${label}-${i}`}>
            <span className="text-muted-foreground">{label}:</span>{" "}
            <span className="font-medium">{value}</span>
          </dd>
        ))}
      </dl>
      {result && compared && result.rows.length > 0 && (
        <Comparison result={result} />
      )}
      {issues && issues.length > 0 && (
        <div className="space-y-2">
          <IssueTable issues={issues} />
          {(part.issue_total ?? 0) > issues.length && (
            <p className="text-sm text-muted-foreground">
              The {issues.length} most urgent of {part.issue_total}.{" "}
              <Link
                href="/issues"
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                All issues
              </Link>
            </p>
          )}
        </div>
      )}
      {result && query && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <DataNotice meta={result.meta} />
          <Button variant="outline" size="sm" asChild>
            <Link href={explorerLink(query)}>
              Open in Explorer <ArrowUpRight aria-hidden />
            </Link>
          </Button>
        </div>
      )}
    </div>
  );
}

export function Answer({ answer }: { answer: AskResponse }) {
  if (answer.status !== "answered")
    return <p className="break-words">{answer.message}</p>;
  // Without a comparison only the total was asked for, whatever rows the query had.
  const compared = !!answer.context?.split_by;
  return (
    <div className="space-y-5">
      {answer.parts.map((part) => (
        <Part key={part.sentence} part={part} compared={compared} />
      ))}
      {answer.unused.length > 0 && (
        <p className="rounded-lg border px-3 py-2 text-sm tone-warning">
          Not used in this answer: {answer.unused.join(", ")}
        </p>
      )}
    </div>
  );
}
