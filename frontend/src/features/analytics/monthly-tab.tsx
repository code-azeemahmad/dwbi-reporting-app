"use client";

import { StatCard } from "@/components/shared/stat-card";
import { SectionCard } from "@/components/shared/section-card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatMonth } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { MonthlyReport } from "@/types/analytics";

import { useMonthlyReport } from "./api";
import { BarList } from "./bar-list";
import { ChartCard, DataTable, NothingMatches } from "./chart-card";
import { DataNotice } from "./data-notice";
import { SelectField } from "./filter-bar";
import { formatValue } from "./format";
import { describeChange, monthlySummary } from "./monthly";
import { ReportError } from "./report-error";
import type { StatePatch } from "./state";
import { TimeChart } from "./time-charts";

function Report({ report }: { report: MonthlyReport }) {
  const { tables, figures, previous_month, is_complete } = report;
  return (
    <>
      <div>
        <h3 className="text-lg font-semibold">
          Monthly report, {formatMonth(report.month)}
        </h3>
        {!is_complete && (
          <p className="text-sm text-muted-foreground">
            This month is not over yet: the figures will still change.
          </p>
        )}
      </div>
      <DataNotice meta={report.meta} />
      <SectionCard title="Summary">
        <ul className="list-disc space-y-1 pl-5 text-sm">
          {monthlySummary(report).map((sentence) => (
            <li key={sentence}>{sentence}</li>
          ))}
        </ul>
      </SectionCard>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {figures.map((f) => (
          <StatCard
            key={f.measure.name}
            label={f.measure.label}
            value={
              f.value === 0
                ? 0
                : formatValue(f.value, f.measure.unit, { short: true })
            }
            hint={describeChange(f, previous_month, is_complete)}
          />
        ))}
      </div>
      <div className="grid gap-4 sm:gap-6 xl:grid-cols-2">
        {tables.trend && (
          <TimeChart
            title="The twelve months up to this one"
            table={tables.trend}
            measures={["issues", "resolved_in_period"]}
            labels={{ issues: "Reported" }}
          />
        )}
        {tables.by_category && (
          <BarList
            title="Issues by problem"
            table={tables.by_category}
            measure="issues"
          />
        )}
        {tables.by_department && (
          <ChartCard title="Departments" className="xl:col-span-2">
            {tables.by_department.rows.length > 0 ? (
              <DataTable caption="Departments" table={tables.by_department} />
            ) : (
              <NothingMatches />
            )}
          </ChartCard>
        )}
        {tables.by_room && (
          <BarList
            title="Rooms with the most issues"
            description="The top 10"
            table={tables.by_room}
            measure="issues"
            className="xl:col-span-2"
          />
        )}
      </div>
    </>
  );
}

/** One month on paper: figures, changes and charts, ready to print or save as PDF. */
export function MonthlyTab({
  month,
  departmentId,
  departments,
  departmentRequired,
  update,
}: {
  month: string | undefined;
  departmentId: string | undefined;
  /** Departments to choose from; empty hides the choice. */
  departments: { value: string; label: string }[];
  departmentRequired: boolean;
  update: (patch: StatePatch) => void;
}) {
  const { data, error, isPlaceholderData, refetch } = useMonthlyReport(
    month,
    departmentId,
  );
  if (error)
    return (
      <>
        <ReportError error={error} onRetry={() => refetch()} />
        {month && (
          <Button
            variant="outline"
            className="mx-auto flex"
            onClick={() => update({ month: undefined })}
          >
            Open the latest report
          </Button>
        )}
      </>
    );
  if (!data)
    return (
      <div role="status" aria-label="Loading the monthly report">
        <Skeleton className="h-96 rounded-xl" />
      </div>
    );
  return (
    <>
      <div
        role="group"
        aria-label="Report"
        className="grid grid-cols-2 gap-3 rounded-xl border bg-card p-3 shadow-xs sm:max-w-xl sm:p-4 print:hidden"
      >
        <SelectField
          id="report-month"
          label="Month"
          value={month ?? data.month}
          options={data.months.map((m) => ({
            value: m,
            label: formatMonth(m),
          }))}
          onChange={(value) => update({ month: value })}
        />
        {departments.length > 0 && (
          <SelectField
            id="report-department"
            label="Department"
            all={departmentRequired ? undefined : "Whole university"}
            value={departmentId ?? data.meta.department_id ?? undefined}
            options={departments}
            onChange={(id) => update({ department_id: id })}
          />
        )}
      </div>
      <div
        aria-busy={isPlaceholderData}
        className={cn(
          "space-y-4 sm:space-y-6",
          isPlaceholderData && "opacity-60 transition-opacity",
        )}
      >
        <Report report={data} />
      </div>
    </>
  );
}
