import { formatDate, formatMonth } from "@/lib/labels";
import type { Unit } from "@/types/analytics";

const NO_VALUE = "–";
const SHORTEN_FROM = 100_000;

const number = new Intl.NumberFormat("en", { maximumFractionDigits: 1 });
const shortNumber = new Intl.NumberFormat("en", {
  notation: "compact",
  maximumFractionDigits: 1,
});

/** A figure with its unit; `short` turns Rs 58,067,000 into Rs 58.1M. */
export function formatValue(
  value: number | null | undefined,
  unit: Unit,
  { short = false }: { short?: boolean } = {},
): string {
  if (value === null || value === undefined) return NO_VALUE;
  const text =
    short && value >= SHORTEN_FROM
      ? shortNumber.format(value)
      : number.format(value);
  switch (unit) {
    case "days":
      return `${text} ${value === 1 ? "day" : "days"}`;
    case "percent":
      return `${text}%`;
    case "currency":
      return `Rs ${text}`;
    default:
      return text;
  }
}

/*
 * One hue, light to dark, for magnitude (dataviz sequential blue). Steps are chosen so
 * the number inside each cell keeps at least 4.5:1 contrast with the ink beside it.
 */
export const HEAT_STEPS = [
  { background: "#cce3fd", ink: "#1c2430" },
  { background: "#9dc8f7", ink: "#1c2430" },
  { background: "#6aabf1", ink: "#1c2430" },
  { background: "#2370cd", ink: "#ffffff" },
  { background: "#1757ac", ink: "#ffffff" },
  { background: "#0e3d7e", ink: "#ffffff" },
] as const;

/** Which step a cell gets, or null for an empty cell. */
export function heatStep(value: number | null, max: number): number | null {
  if (!value || max <= 0) return null;
  const step = Math.ceil((value / max) * HEAT_STEPS.length) - 1;
  return Math.min(Math.max(step, 0), HEAT_STEPS.length - 1);
}

const YEAR_LENGTH = 4;
const MONTH_LENGTH = 7;

/** A year, month or day as the API names it, in words. */
export function periodLabel(key: string): string {
  if (key.length === YEAR_LENGTH) return key;
  return key.length === MONTH_LENGTH ? formatMonth(key) : formatDate(key);
}

/** First and last day of a month such as "2026-02". */
export function monthBounds(month: string): {
  date_from: string;
  date_to: string;
} {
  const [year, number] = month.split("-").map(Number);
  const last = new Date(Date.UTC(year, number, 0)).getUTCDate();
  return { date_from: `${month}-01`, date_to: `${month}-${last}` };
}

// Pixels: the width inside a card on portrait A4.
const PRINT_WIDTH = 600;

/** Style that shrinks a wide table to the printed page; use with PRINT_ZOOM. */
export function printZoom(
  columns: number,
  { row = 150, column = 125 }: { row?: number; column?: number } = {},
): React.CSSProperties {
  const zoom = Math.min(1, PRINT_WIDTH / (row + columns * column));
  return { "--print-zoom": zoom } as React.CSSProperties;
}

export const PRINT_ZOOM =
  "print:[zoom:var(--print-zoom)] print:[&_th]:whitespace-normal";
