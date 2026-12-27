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
