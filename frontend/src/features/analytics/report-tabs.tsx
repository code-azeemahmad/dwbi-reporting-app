"use client";

import {
  AlertTriangle,
  Banknote,
  CheckCircle2,
  ClipboardList,
  Clock,
  Hourglass,
  RotateCcw,
  Timer,
} from "lucide-react";

import { StatCard, type StatTone } from "@/components/shared/stat-card";
import type { AnalyticsReport, ReportTable, Totals } from "@/types/analytics";

import { BarList } from "./bar-list";
import { ChartCard, DataTable } from "./chart-card";
import { formatValue } from "./format";
import { Heatmap } from "./heatmap";
import { TimeChart } from "./time-charts";

export interface ReportTabProps {
  report: AnalyticsReport;
  /** Opens one department's classrooms (administrator, whole university in view). */
  onOpenDepartment?: (id: string) => void;
}

const GRID = "grid gap-4 sm:gap-6 xl:grid-cols-2";
const WIDE = "xl:col-span-2";

const LOOKS: Record<
  string,
  { icon: React.ComponentProps<typeof StatCard>["icon"]; tone?: StatTone }
> = {
  issues: { icon: ClipboardList },
  open: { icon: Hourglass, tone: "info" },
  delayed: { icon: AlertTriangle, tone: "danger" },
  resolved: { icon: CheckCircle2, tone: "success" },
  avg_resolution_days: { icon: Clock },
  median_resolution_days: { icon: Clock },
  on_time_pct: { icon: Timer },
  reopened_pct: { icon: RotateCcw },
  repair_cost: { icon: Banknote },
};

/** Key figures in the order given; the wording and units come from the API. */
function KeyFigures({
  totals,
  names,
  hints = {},
}: {
  totals: Totals;
  names: string[];
  hints?: Record<string, string>;
}) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      {names.map((name) => {
        const measure = totals.measures.find((m) => m.name === name);
        if (!measure) return null;
        const value = totals.values[name];
        return (
          <StatCard
            key={name}
            label={measure.label}
            value={
              value === 0
                ? 0
                : formatValue(value, measure.unit, { short: true })
            }
            hint={hints[name]}
            {...LOOKS[name]}
          />
        );
      })}
    </div>
  );
}

export function OverviewTab({ report }: ReportTabProps) {
  const { tables, totals, meta } = report;
  const target = `Target: ${meta.target_days} days`;
  return (
    <>
      <KeyFigures
        totals={totals}
        names={[
          "issues",
          "open",
          "delayed",
          "on_time_pct",
          "avg_resolution_days",
          "median_resolution_days",
          "reopened_pct",
          "repair_cost",
        ]}
        hints={{
          delayed: `Open over ${meta.target_days} days`,
          on_time_pct: target,
        }}
      />
      <div className={GRID}>
        {tables.trend && (
          <TimeChart
            title="Reported and resolved each month"
            table={tables.trend}
            measures={["issues", "resolved_in_period"]}
            labels={{ issues: "Reported" }}
            exportName="trend"
          />
        )}
        {tables.backlog && (
          <TimeChart
            title="Backlog week by week"
            description="Issues still open at the end of each Sunday"
            table={tables.backlog}
            measures={["open_at_date", "delayed_at_date"]}
            exportName="backlog"
          />
        )}
        {tables.by_status && (
          <BarList
            title="Where issues stand now"
            table={tables.by_status}
            measure="issues"
            exportName="by_status"
            className={WIDE}
          />
        )}
      </div>
    </>
  );
}

export function DepartmentsTab({ report, onOpenDepartment }: ReportTabProps) {
  const departments = report.tables.by_department;
  const heatmap = report.matrices.department_by_category;
  return (
    <div className={GRID}>
      {departments && (
        <>
          <BarList
            title="Issues by department"
            description="Choose a department to open its classrooms"
            table={departments}
            measure="issues"
            detail="open"
            exportName="by_department"
            onSelect={onOpenDepartment}
          />
          <BarList
            title="Issues per room"
            description="Compares departments of different sizes fairly"
            table={sortedBy(departments, "issues_per_room")}
            measure="issues_per_room"
            onSelect={onOpenDepartment}
          />
        </>
      )}
      {heatmap && (
        <Heatmap
          title="Which problems each department has"
          matrix={heatmap}
          exportName="department_by_category"
          onSelectRow={onOpenDepartment}
          className={WIDE}
        />
      )}
      {departments && (
        <ChartCard title="Departments side by side" className={WIDE}>
          <DataTable caption="Departments side by side" table={departments} />
        </ChartCard>
      )}
    </div>
  );
}

function sortedBy(table: ReportTable, measure: string): ReportTable {
  const value = (r: ReportTable["rows"][number]) => r.values[measure] ?? -1;
  return {
    ...table,
    rows: [...table.rows].sort((a, b) => value(b) - value(a)),
  };
}

export function ClassroomsTab({ report }: ReportTabProps) {
  const { tables, matrices } = report;
  return (
    <div className={GRID}>
      {matrices.room_by_category && (
        <Heatmap
          title="Which problems each room has"
          description="The rooms with the most issues"
          matrix={matrices.room_by_category}
          exportName="room_by_category"
          className={WIDE}
        />
      )}
      {tables.by_room && (
        <BarList
          title="Rooms with the most issues"
          description="The top 15; the CSV has every room"
          table={tables.by_room}
          measure="issues"
          detail="open"
          exportName="by_room"
        />
      )}
      <div className="grid content-start gap-4 sm:gap-6">
        {tables.by_building && (
          <BarList
            title="Issues by building"
            table={tables.by_building}
            measure="issues"
            detail="open"
            exportName="by_building"
          />
        )}
        {tables.by_room_type && (
          <BarList
            title="Issues per room, by type"
            description="How often each kind of room needs attention"
            table={tables.by_room_type}
            measure="issues_per_room"
            exportName="by_room_type"
          />
        )}
      </div>
    </div>
  );
}

export function ProblemsTab({ report }: ReportTabProps) {
  const { tables, matrices } = report;
  return (
    <div className={GRID}>
      {tables.by_category && (
        <BarList
          title="Issues by problem"
          table={tables.by_category}
          measure="issues"
          detail="open"
          exportName="by_category"
        />
      )}
      {tables.by_priority && (
        <BarList
          title="Issues by priority"
          table={tables.by_priority}
          measure="issues"
          detail="open"
          exportName="by_priority"
        />
      )}
      {matrices.category_by_month && (
        <Heatmap
          title="When each problem happens"
          description="Issues reported per month; darker months point to a season"
          matrix={matrices.category_by_month}
          exportName="category_by_month"
          className={WIDE}
        />
      )}
    </div>
  );
}

const STAGES = [
  "days_waiting",
  "days_review",
  "days_approved",
  "days_repair",
  "days_closing",
];

/** The average time in each stage, as one row per stage. */
function stageTable({ measures, values }: Totals): ReportTable {
  const stages = measures.filter((m) => STAGES.includes(m.name));
  return {
    dimension: "Stage",
    measures: [
      {
        name: "days",
        label: "Average time",
        unit: "days",
        description: "Average time an issue spends in this stage",
      },
    ],
    rows: stages
      .filter((m) => values[m.name] !== null)
      .map((m) => ({
        key: m.name,
        label: m.label,
        values: { days: values[m.name] },
      })),
  };
}

export function PerformanceTab({ report, onOpenDepartment }: ReportTabProps) {
  const { tables, totals, meta } = report;
  return (
    <>
      <KeyFigures
        totals={totals}
        names={[
          "avg_resolution_days",
          "median_resolution_days",
          "on_time_pct",
          "reopened_pct",
        ]}
        hints={{ on_time_pct: `Target: ${meta.target_days} days` }}
      />
      <div className={GRID}>
        <BarList
          title="Where the time goes"
          description="Average time an issue spends in each stage"
          table={stageTable(totals)}
          measure="days"
        />
        {tables.on_time_trend && (
          <TimeChart
            title="Resolved on time"
            description={`Share resolved within ${meta.target_days} days, by month of resolution`}
            table={tables.on_time_trend}
            measures={["on_time_pct_in_period"]}
            exportName="on_time_trend"
          />
        )}
        {tables.speed_by_department && (
          <BarList
            title="Slowest departments"
            description="Average time to resolve; the table shows every stage"
            table={tables.speed_by_department}
            measure="avg_resolution_days"
            exportName="speed_by_department"
            onSelect={onOpenDepartment}
          />
        )}
        {tables.speed_by_category && (
          <BarList
            title="Slowest problems to resolve"
            description="Average time to resolve; the table shows every stage"
            table={tables.speed_by_category}
            measure="avg_resolution_days"
            exportName="speed_by_category"
          />
        )}
      </div>
    </>
  );
}

export function CostsTab({ report, onOpenDepartment }: ReportTabProps) {
  const { tables, totals } = report;
  return (
    <>
      <KeyFigures
        totals={totals}
        names={[
          "repair_cost",
          "labour_cost",
          "material_cost",
          "avg_repair_cost",
        ]}
      />
      <div className={GRID}>
        {tables.cost_trend && (
          <TimeChart
            title="Repair cost each month"
            description="In rupees, by the month work started"
            table={tables.cost_trend}
            measures={["labour_cost", "material_cost"]}
            kind="stacked"
            exportName="cost_trend"
            className={WIDE}
          />
        )}
        {tables.cost_by_department && (
          <BarList
            title="Cost by department"
            table={tables.cost_by_department}
            measure="repair_cost"
            exportName="cost_by_department"
            onSelect={onOpenDepartment}
          />
        )}
        {tables.cost_by_category && (
          <BarList
            title="Cost by problem"
            table={tables.cost_by_category}
            measure="repair_cost"
            exportName="cost_by_category"
          />
        )}
        {tables.by_vendor && (
          <BarList
            title="Cost by vendor"
            table={tables.by_vendor}
            measure="repair_cost"
            detail="repair_jobs"
            exportName="by_vendor"
          />
        )}
        {tables.cost_by_room && (
          <BarList
            title="Most expensive rooms"
            description="The top 15; the CSV has every room"
            table={tables.cost_by_room}
            measure="repair_cost"
            exportName="cost_by_room"
          />
        )}
      </div>
    </>
  );
}
