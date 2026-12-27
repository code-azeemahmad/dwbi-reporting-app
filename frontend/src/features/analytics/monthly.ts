import { formatMonth } from "@/lib/labels";
import type { MonthlyFigure, MonthlyReport } from "@/types/analytics";

import { formatValue } from "./format";

const FULL_PERCENT = 100;
// How things stood on one day, not what happened during the month.
const LEVELS = ["open_at_date", "delayed_at_date"];
const amount = new Intl.NumberFormat("en", { maximumFractionDigits: 1 });
const whole = new Intl.NumberFormat("en", { maximumFractionDigits: 0 });

const signed = (value: number, text: string) =>
  `${value > 0 ? "+" : "−"}${text}`;

/** How a figure moved since the month before, for the line under it. */
export function describeChange(
  { value, previous, measure }: MonthlyFigure,
  previousMonth: string | null,
  isComplete: boolean,
): string | undefined {
  if (!previousMonth || previous === null || value === null) return undefined;
  const month = formatMonth(previousMonth);
  // A few days against a whole month would always look like a fall.
  if (!isComplete) {
    const before = formatValue(previous, measure.unit, { short: true });
    return LEVELS.includes(measure.name)
      ? `${before} at the end of ${month}`
      : `${before} in all of ${month}`;
  }
  const change = value - previous;
  if (change === 0) return `Same as ${month}`;
  const size = Math.abs(change);
  if (measure.unit === "percent")
    return `${signed(change, amount.format(size))} points from ${month}`;
  if (measure.unit === "days")
    return `${signed(change, amount.format(size))} days from ${month}`;
  if (previous === 0) return `None in ${month}`;
  const share = whole.format((size / previous) * FULL_PERCENT);
  return `${signed(change, share)}% from ${month}`;
}

function comparison(figure: MonthlyFigure, month: string): string {
  const { value, previous } = figure;
  if (value === null || !previous) return "";
  if (value === previous) return `, as many as in ${month}`;
  const share = whole.format(
    (Math.abs(value - previous) / previous) * FULL_PERCENT,
  );
  return `, ${share}% ${value > previous ? "more" : "fewer"} than in ${month}`;
}

/** The month in a few sentences, for readers who will not study the charts. */
export function monthlySummary(report: MonthlyReport): string[] {
  const { month, previous_month, is_complete, figures, tables } = report;
  const find = (name: string) => figures.find((f) => f.measure.name === name);
  const name = formatMonth(month);
  const issues = find("issues");
  const resolved = whole.format(find("resolved_in_period")?.value ?? 0);
  const count = whole.format(issues?.value ?? 0);
  const compared =
    issues && is_complete && previous_month
      ? comparison(issues, formatMonth(previous_month))
      : "";
  const sentences = [
    !issues?.value
      ? `No issues were reported in ${name}, and ${resolved} were resolved.`
      : is_complete
        ? `${count} issues were reported in ${name}${compared}, and ${resolved} were resolved.`
        : `${count} issues have been reported in ${name} so far, and ${resolved} were resolved.`,
  ];
  const top = tables.by_category?.rows[0];
  if (top?.values.issues)
    sentences.push(
      `${top.label} was the most common problem, with ${whole.format(top.values.issues)} issues.`,
    );
  const open = find("open_at_date");
  if (open && open.value !== null) {
    const when = is_complete ? "were open at the end of the month" : "are open";
    const before =
      is_complete && open.previous !== null
        ? `, compared with ${whole.format(open.previous)} a month earlier`
        : "";
    sentences.push(`${whole.format(open.value)} issues ${when}${before}.`);
  }
  const cost = find("repair_cost");
  if (cost?.value)
    sentences.push(
      `Repairs started in the month cost ${formatValue(cost.value, "currency", { short: true })}.`,
    );
  return sentences;
}
