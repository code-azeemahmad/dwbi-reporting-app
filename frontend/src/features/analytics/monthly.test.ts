import { describe, expect, it } from "vitest";

import type { MonthlyFigure, MonthlyReport, Unit } from "@/types/analytics";

import { describeChange, monthlySummary } from "./monthly";

const figure = (
  value: number | null,
  previous: number | null,
  unit: Unit = "count",
  name = "issues",
): MonthlyFigure => ({
  measure: { name, label: name, unit, description: "" },
  value,
  previous,
});

describe("describeChange", () => {
  it("compares counts and costs in per cent", () => {
    expect(describeChange(figure(110, 100), "2026-10", true)).toBe(
      "+10% from Oct 2026",
    );
    expect(describeChange(figure(75, 100, "currency"), "2026-10", true)).toBe(
      "−25% from Oct 2026",
    );
    expect(describeChange(figure(5, 5), "2026-10", true)).toBe(
      "Same as Oct 2026",
    );
  });

  it("compares shares in points and times in days", () => {
    expect(describeChange(figure(45.6, 42.1, "percent"), "2026-10", true)).toBe(
      "+3.5 points from Oct 2026",
    );
    expect(describeChange(figure(9, 10.2, "days"), "2026-10", true)).toBe(
      "−1.2 days from Oct 2026",
    );
  });

  it("does not divide by nothing", () => {
    expect(describeChange(figure(4, 0), "2026-10", true)).toBe(
      "None in Oct 2026",
    );
    expect(describeChange(figure(4, null), "2026-10", true)).toBeUndefined();
    expect(describeChange(figure(4, 3), null, true)).toBeUndefined();
  });

  it("gives no rate of change for a month that is still running", () => {
    expect(describeChange(figure(80, 100), "2026-11", false)).toBe(
      "100 in all of Nov 2026",
    );
    const open = figure(80, 90, "count", "open_at_date");
    expect(describeChange(open, "2026-11", false)).toBe(
      "90 at the end of Nov 2026",
    );
  });
});

describe("monthlySummary", () => {
  const report = {
    month: "2026-11",
    previous_month: "2026-10",
    is_complete: true,
    figures: [
      figure(328, 352),
      figure(285, 347, "count", "resolved_in_period"),
      figure(90, 97, "count", "open_at_date"),
      figure(2_768_700, 4_794_800, "currency", "repair_cost"),
    ],
    tables: {
      by_category: {
        dimension: "Problem",
        measures: [],
        rows: [{ key: "c", label: "Lighting", values: { issues: 82 } }],
      },
    },
  } as unknown as MonthlyReport;

  it("puts the month into sentences", () => {
    expect(monthlySummary(report)).toEqual([
      "328 issues were reported in Nov 2026, 7% fewer than in Oct 2026, and 285 were resolved.",
      "Lighting was the most common problem, with 82 issues.",
      "90 issues were open at the end of the month, compared with 97 a month earlier.",
      "Repairs started in the month cost Rs 2.8M.",
    ]);
  });

  it("does not compare a month that is still running", () => {
    expect(monthlySummary({ ...report, is_complete: false })[0]).toBe(
      "328 issues have been reported in Nov 2026 so far, and 285 were resolved.",
    );
  });

  it("says when nothing happened", () => {
    const quiet = {
      ...report,
      figures: [
        figure(0, 3),
        figure(2, 5, "count", "resolved_in_period"),
        figure(4, 6, "count", "open_at_date"),
      ],
      tables: {},
    } as unknown as MonthlyReport;
    expect(monthlySummary(quiet)).toEqual([
      "No issues were reported in Nov 2026, and 2 were resolved.",
      "4 issues were open at the end of the month, compared with 6 a month earlier.",
    ]);
  });
});
