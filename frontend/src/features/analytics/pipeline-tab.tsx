"use client";

import {
  CheckCircle2,
  Clock,
  LoaderCircle,
  Rows3,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { SectionCard } from "@/components/shared/section-card";
import { StatCard } from "@/components/shared/stat-card";
import { EmptyState, LoadingRows } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDateTime } from "@/lib/labels";
import type { PipelineRun, PipelineStatus } from "@/types/analytics";

import { usePipeline } from "./api";
import { ReportError } from "./report-error";

const STATUS_TEXT = {
  succeeded: "Succeeded",
  failed: "Failed",
  running: "Running",
} as const;
const STATUS_TONE = {
  succeeded: "tone-success",
  failed: "tone-danger",
  running: "tone-info",
} as const;
const LAYER_LABELS: Record<string, string> = {
  bronze: "Data lake (bronze)",
  silver: "Lakehouse (silver)",
  raw: "Warehouse loading area",
  dbt: "Data vault and star schema",
  mart: "Star schema",
};

function duration(run: PipelineRun): string {
  if (!run.finished_at) return "–";
  const seconds =
    (Date.parse(run.finished_at) - Date.parse(run.started_at)) / 1000;
  return `${Math.round(seconds)} s`;
}

/** Green only once the latest run has finished and every test passed. */
export function runOutcome({ runs, tests_failed }: PipelineStatus) {
  if (runs[0].status === "failed" || tests_failed > 0)
    return { icon: XCircle, tone: "danger" as const };
  if (runs[0].status === "running")
    return { icon: LoaderCircle, tone: "info" as const };
  return { icon: CheckCircle2, tone: "success" as const };
}

function LatestRun({ status }: { status: PipelineStatus }) {
  const [latest] = status.runs;
  const rejected = status.steps.reduce((sum, s) => sum + s.quarantined, 0);
  const tests = status.tests_passed + status.tests_failed;
  const outcome = runOutcome(status);
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      <StatCard
        label="Latest run"
        value={STATUS_TEXT[latest.status]}
        hint={formatDateTime(latest.started_at)}
        {...outcome}
      />
      <StatCard label="Time taken" value={duration(latest)} icon={Clock} />
      <StatCard
        label="Data tests passed"
        value={tests > 0 ? `${status.tests_passed} of ${tests}` : "Not run"}
        icon={ShieldCheck}
        tone={
          tests === 0
            ? "neutral"
            : status.tests_failed > 0
              ? "danger"
              : "success"
        }
      />
      <StatCard
        label="Rows set aside"
        value={rejected}
        hint="Did not pass the checks"
        icon={Rows3}
        tone="warning"
      />
    </div>
  );
}

type Step = PipelineStatus["steps"][number];

interface Layer {
  name: string;
  steps: Step[];
}

/** One entry per layer, in the order the pipeline works through them. */
export function byLayer(steps: Step[]): Layer[] {
  const layers = new Map<string, Step[]>();
  for (const step of steps) {
    layers.set(step.layer, [...(layers.get(step.layer) ?? []), step]);
  }
  return [...layers].map(([name, own]) => ({ name, steps: own }));
}

function LayerDetails({ layer }: { layer: Layer }) {
  // The transformation step reports no counts; its tables are counted once published.
  const counted = layer.steps.some((s) => s.rows !== null);
  const rows = layer.steps.reduce((sum, s) => sum + (s.rows ?? 0), 0);
  const rejected = layer.steps.reduce((sum, s) => sum + s.quarantined, 0);
  return (
    <details className="group rounded-lg border">
      <summary className="flex cursor-pointer flex-wrap items-baseline justify-between gap-x-4 rounded-lg px-3 py-2.5 text-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50">
        <span className="font-medium">
          {LAYER_LABELS[layer.name] ?? layer.name}
        </span>
        <span className="text-muted-foreground tabular-nums">
          {layer.steps.length} tables
          {counted && `, ${rows.toLocaleString("en")} rows`}
          {rejected > 0 && `, ${rejected.toLocaleString("en")} set aside`}
        </span>
      </summary>
      <ul className="border-t px-3 py-2 text-sm">
        {layer.steps.map((s) => (
          <li key={s.name} className="flex justify-between gap-4 py-1">
            <span className="min-w-0 font-mono text-xs leading-5 break-all">
              {s.name}
            </span>
            {s.rows !== null && (
              <span className="shrink-0 tabular-nums">
                {s.rows.toLocaleString("en")}
              </span>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}

function RunsTable({ runs }: { runs: PipelineRun[] }) {
  return (
    <Table>
      <caption className="sr-only">Recent pipeline runs</caption>
      <TableHeader>
        <TableRow>
          <TableHead scope="col">Started</TableHead>
          <TableHead scope="col">Result</TableHead>
          <TableHead scope="col" className="text-right">
            Time taken
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {runs.map((run) => (
          <TableRow key={run.run_id}>
            <TableCell>{formatDateTime(run.started_at)}</TableCell>
            <TableCell>
              <Badge variant="outline" className={STATUS_TONE[run.status]}>
                {STATUS_TEXT[run.status]}
              </Badge>
              {run.error && (
                <span className="ml-2 text-xs break-words text-muted-foreground">
                  {run.error}
                </span>
              )}
            </TableCell>
            <TableCell className="text-right tabular-nums">
              {duration(run)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

/** Whether the data behind the charts can be trusted (administrators only). */
export function PipelineTab() {
  const { data, error, refetch } = usePipeline();
  if (error) return <ReportError error={error} onRetry={() => refetch()} />;
  if (!data) return <LoadingRows label="Loading pipeline status" />;
  if (data.runs.length === 0) {
    return (
      <EmptyState
        title="The pipeline has not run yet"
        description="Its runs, row counts and test results will appear here."
      />
    );
  }
  return (
    <>
      <LatestRun status={data} />
      {data.failed_tests.length > 0 && (
        <SectionCard
          title="Failed tests"
          description="The dashboards keep the last good data until these pass"
        >
          <ul className="list-disc space-y-1 pl-5 font-mono text-sm break-all">
            {data.failed_tests.map((name) => (
              <li key={name}>{name}</li>
            ))}
          </ul>
        </SectionCard>
      )}
      <div className="grid gap-4 sm:gap-6 xl:grid-cols-2">
        <SectionCard
          title="Layers of the latest run"
          description="Open a layer to see its tables"
          className="min-w-0 self-start"
          bodyClassName="space-y-2"
        >
          {byLayer(data.steps).map((layer) => (
            <LayerDetails key={layer.name} layer={layer} />
          ))}
        </SectionCard>
        <SectionCard title="Recent runs" className="min-w-0 self-start">
          <RunsTable runs={data.runs} />
        </SectionCard>
      </div>
    </>
  );
}
