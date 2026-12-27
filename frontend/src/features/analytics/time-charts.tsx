"use client";

import { useRef } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { MeasureInfo, ReportTable } from "@/types/analytics";

import { ChartCard, NothingMatches } from "./chart-card";
import { formatValue, periodLabel } from "./format";

/* Same validated pair and chrome as the dashboards (features/dashboard/charts.tsx). */
const SERIES = ["#257de0", "#f47230"] as const;
const GRID = "#e6e8ec";
const TEXT_SECONDARY = "#5f6673";
const AXIS_TICK = { fill: TEXT_SECONDARY, fontSize: 12 };
const LEGEND_STYLE = { fontSize: 12, color: TEXT_SECONDARY };
const HEIGHT = 260;

function withLabels(
  table: ReportTable,
  names: Record<string, string>,
): ReportTable {
  return {
    ...table,
    measures: table.measures.map((m) => ({
      ...m,
      label: names[m.name] ?? m.label,
    })),
    rows: table.rows.map((r) => ({ ...r, label: periodLabel(r.label) })),
  };
}

interface TimeChartProps {
  title: string;
  description?: string;
  table: ReportTable;
  /** One or two measures in the same unit: they share one axis. */
  measures: [string] | [string, string];
  /** Clearer wording for a measure in this chart, e.g. "Reported" for "Issues". */
  labels?: Record<string, string>;
  kind?: "line" | "stacked";
  exportName?: string;
  /** Called with the period under the pointer. Give another way to choose it as well. */
  onSelect?: (key: string) => void;
  className?: string;
}

/** The point nearest to a click, for points spread evenly over the plot. */
export function nearestIndex(
  x: number,
  plot: { left: number; width: number },
  count: number,
): number {
  if (plot.width <= 0 || count < 2) return 0;
  const position = Math.round(((x - plot.left) / plot.width) * (count - 1));
  return Math.min(Math.max(position, 0), count - 1);
}

/** A value with no neighbour on either side: a line alone would not show it. */
export function isIsolated(
  rows: ReportTable["rows"],
  measure: string,
  index: number,
): boolean {
  const has = (i: number) => (rows[i]?.values[measure] ?? null) !== null;
  return has(index) && !has(index - 1) && !has(index + 1);
}

function LonePoint({
  cx,
  cy,
  colour,
  visible,
}: {
  cx?: number;
  cy?: number;
  colour: string;
  visible: boolean;
}) {
  if (!visible || cx === undefined || cy === undefined) return null;
  return <circle cx={cx} cy={cy} r={4} fill={colour} />;
}

function chartParts(measures: MeasureInfo[]) {
  const [first] = measures;
  const unitOf = new Map(measures.map((m) => [m.label, m.unit]));
  return [
    <CartesianGrid key="grid" vertical={false} stroke={GRID} />,
    <XAxis
      key="x"
      dataKey="label"
      tick={AXIS_TICK}
      axisLine={false}
      tickLine={false}
      minTickGap={24}
    />,
    <YAxis
      key="y"
      width={first.unit === "currency" ? 72 : 44}
      allowDecimals={first.unit !== "count"}
      domain={first.unit === "percent" ? [0, 100] : [0, "auto"]}
      tick={AXIS_TICK}
      tickFormatter={(v: number) =>
        first.unit === "days"
          ? String(v)
          : formatValue(v, first.unit, { short: true })
      }
      axisLine={false}
      tickLine={false}
    />,
    <Tooltip
      key="tooltip"
      cursor={{ stroke: GRID, fill: "rgba(37,125,224,0.08)" }}
      formatter={(value, name) => [
        formatValue(
          typeof value === "number" ? value : null,
          unitOf.get(String(name)) ?? "count",
        ),
        name,
      ]}
    />,
    measures.length > 1 && (
      <Legend
        key="legend"
        wrapperStyle={LEGEND_STYLE}
        // Keep the order of the measures, and text in the text colour.
        itemSorter={null}
        formatter={(label) => (
          <span style={{ color: TEXT_SECONDARY }}>{label}</span>
        )}
      />
    ),
  ];
}

/** Change over time: lines for levels, stacked bars for parts of a total. */
export function TimeChart({
  title,
  description,
  table: raw,
  measures: names,
  labels = {},
  kind = "line",
  exportName,
  onSelect,
  className,
}: TimeChartProps) {
  const frame = useRef<HTMLDivElement>(null);
  const table = withLabels(raw, labels);
  const measures = names
    .map((n) => table.measures.find((m) => m.name === n))
    .filter((m): m is MeasureInfo => !!m);
  const data = table.rows.map((r) => ({ label: r.label, ...r.values }));
  const last = table.rows.at(-1);
  const spoken =
    last &&
    `${title}. ${table.rows.length} periods from ${table.rows[0].label} to ${last.label}. Latest: ${measures
      .map((m) => `${m.label} ${formatValue(last.values[m.name], m.unit)}`)
      .join(", ")}. The table view has every value.`;
  const margin = { top: 8, right: 16, bottom: 0, left: 0 };
  // Not from the chart's hover state: that is one frame behind, so a tap would miss it.
  const select = (event: { clientX: number }) => {
    const plot = frame.current
      ?.querySelector(".recharts-cartesian-grid")
      ?.getBoundingClientRect();
    if (!plot) return;
    const key =
      table.rows[nearestIndex(event.clientX, plot, table.rows.length)]?.key;
    if (key) onSelect?.(key);
  };
  const pointer = onSelect ? "[&_.recharts-surface]:cursor-pointer" : undefined;
  return (
    <ChartCard
      title={title}
      description={description}
      table={table}
      exportName={exportName}
      className={className}
    >
      {data.length === 0 || measures.length === 0 ? (
        <NothingMatches />
      ) : (
        <div ref={frame} role="img" aria-label={spoken} className={pointer}>
          <ResponsiveContainer
            width="100%"
            height={HEIGHT}
            onResize={(width) =>
              frame.current?.style.setProperty("--chart-width", String(width))
            }
          >
            {kind === "line" ? (
              <LineChart
                data={data}
                margin={margin}
                onClick={(_, event) => select(event)}
              >
                {chartParts(measures)}
                {measures.map((m, i) => (
                  <Line
                    key={m.name}
                    type="linear"
                    dataKey={m.name}
                    name={m.label}
                    stroke={SERIES[i]}
                    strokeWidth={2}
                    dot={(point) => (
                      <LonePoint
                        key={`${m.name}-${point.index}`}
                        cx={point.cx}
                        cy={point.cy}
                        colour={SERIES[i]}
                        visible={isIsolated(table.rows, m.name, point.index)}
                      />
                    )}
                    activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }}
                    isAnimationActive={false}
                  />
                ))}
              </LineChart>
            ) : (
              <BarChart data={data} margin={margin}>
                {chartParts(measures)}
                {measures.map((m, i) => (
                  <Bar
                    key={m.name}
                    dataKey={m.name}
                    name={m.label}
                    stackId="total"
                    fill={SERIES[i]}
                    maxBarSize={24}
                    stroke="#fff"
                    strokeWidth={1}
                    radius={i === measures.length - 1 ? [4, 4, 0, 0] : 0}
                    isAnimationActive={false}
                  />
                ))}
              </BarChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
    </ChartCard>
  );
}
