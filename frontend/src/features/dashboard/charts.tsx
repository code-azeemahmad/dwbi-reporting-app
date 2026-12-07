"use client";

import { useId, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { SectionCard } from "@/components/shared/section-card";
import { Button } from "@/components/ui/button";
import { formatMonth } from "@/lib/labels";
import type { CountItem } from "@/types/api";

/*
 * Chart tokens (validated with the dataviz palette validator, light mode):
 * series-1 blue, series-2 orange; orange is < 3:1 on white, so every chart has a legend
 * or direct labels plus a table view. Bars <= 24px, 4px rounded data end, hairline grid.
 */
const SERIES_1 = "#257de0";
const SERIES_2 = "#f47230";
const GRID = "#e6e8ec";
const TEXT_SECONDARY = "#5f6673";
const BAR_SIZE = 20;
const AXIS_TICK = { fill: TEXT_SECONDARY, fontSize: 12 };

function DataTable({
  caption,
  columns,
  rows,
}: {
  caption: string;
  columns: string[];
  rows: (string | number)[][];
}) {
  return (
    <table className="mt-3 w-full text-sm">
      <caption className="sr-only">{caption}</caption>
      <thead>
        <tr className="border-b text-left text-muted-foreground">
          {columns.map((c) => (
            <th key={c} scope="col" className="py-1 font-medium">
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={String(row[0])} className="border-b last:border-0">
            {row.map((cell, i) => (
              <td key={i} className="py-1 tabular-nums">
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function ChartCard({
  title,
  table,
  children,
}: {
  title: string;
  table: React.ReactNode;
  children: React.ReactNode;
}) {
  const [showTable, setShowTable] = useState(false);
  const tableId = useId();
  return (
    <SectionCard
      title={title}
      className="min-w-0"
      action={
        <Button
          variant="ghost"
          size="sm"
          aria-expanded={showTable}
          aria-controls={tableId}
          onClick={() => setShowTable((v) => !v)}
        >
          {showTable ? "Show chart" : "Show table"}
        </Button>
      }
    >
      <div id={tableId} className="min-w-0">
        {showTable ? table : children}
      </div>
    </SectionCard>
  );
}

function EmptyChart() {
  return (
    <p className="rounded-lg bg-muted/60 py-10 text-center text-sm text-muted-foreground">
      No data yet
    </p>
  );
}

/** Single-series horizontal bar chart (magnitude by category); end labels carry the counts. */
export function CountBarChart({
  title,
  data,
}: {
  title: string;
  data: CountItem[];
}) {
  const rows = data.filter((d) => d.count > 0);
  const height = Math.max(120, rows.length * 36 + 24);
  return (
    <ChartCard
      title={title}
      table={
        <DataTable
          caption={title}
          columns={["Item", "Issues"]}
          rows={data.map((d) => [d.label, d.count])}
        />
      }
    >
      {rows.length === 0 ? (
        <EmptyChart />
      ) : (
        <div
          role="img"
          aria-label={`${title}: ${rows.map((d) => `${d.label} ${d.count}`).join(", ")}`}
        >
          <ResponsiveContainer width="100%" height={height}>
            <BarChart
              data={rows}
              layout="vertical"
              margin={{ top: 0, right: 32, bottom: 0, left: 8 }}
            >
              <CartesianGrid horizontal={false} stroke={GRID} />
              <XAxis
                type="number"
                allowDecimals={false}
                tick={AXIS_TICK}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                type="category"
                dataKey="label"
                width={130}
                tick={AXIS_TICK}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{ fill: "rgba(37,125,224,0.08)" }}
                formatter={(value) => [value, "Issues"]}
              />
              <Bar
                dataKey="count"
                fill={SERIES_1}
                barSize={BAR_SIZE}
                radius={[0, 4, 4, 0]}
                isAnimationActive={false}
              >
                <LabelList
                  dataKey="count"
                  position="right"
                  fill={TEXT_SECONDARY}
                  fontSize={12}
                />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </ChartCard>
  );
}

/** Two-series trend (reported vs resolved per month) on one shared axis, with legend. */
export function TrendChart({
  data: rawData,
}: {
  data: { month: string; reported: number; resolved: number }[];
}) {
  const data = rawData.map((d) => ({ ...d, month: formatMonth(d.month) }));
  const title = "Reported vs resolved (last 6 months)";
  return (
    <ChartCard
      title={title}
      table={
        <DataTable
          caption={title}
          columns={["Month", "Reported", "Resolved"]}
          rows={data.map((d) => [d.month, d.reported, d.resolved])}
        />
      }
    >
      <div
        role="img"
        aria-label={`${title}: ${data.map((d) => `${d.month} reported ${d.reported}, resolved ${d.resolved}`).join("; ")}`}
      >
        <ResponsiveContainer width="100%" height={240}>
          <LineChart
            data={data}
            margin={{ top: 8, right: 16, bottom: 0, left: -16 }}
          >
            <CartesianGrid vertical={false} stroke={GRID} />
            <XAxis
              dataKey="month"
              tick={AXIS_TICK}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              allowDecimals={false}
              tick={AXIS_TICK}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip cursor={{ stroke: GRID, strokeWidth: 1 }} />
            <Legend
              iconType="plainline"
              wrapperStyle={{ fontSize: 12, color: TEXT_SECONDARY }}
            />
            <Line
              type="monotone"
              dataKey="reported"
              name="Reported"
              stroke={SERIES_1}
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 5 }}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="resolved"
              name="Resolved"
              stroke={SERIES_2}
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 5 }}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}
