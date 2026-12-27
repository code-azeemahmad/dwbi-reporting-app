import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { ExploreResult } from "@/types/analytics";

import { asMatrix, asTable, cutNote } from "./explore-result";
import { PivotTable } from "./pivot-table";

const dimension = (name: string, label: string, is_time = false) => ({
  name,
  label,
  is_time,
  drill_to: null,
});

const pivot: ExploreResult = {
  meta: {
    data_as_of: "2026-12-20T12:00:00Z",
    data_date: "2026-12-20",
    target_days: 7,
    includes_sample_data: true,
    scope: "department",
    department_id: "d1",
    department_name: "Physics",
  },
  measure: {
    name: "avg_resolution_days",
    label: "Average time to resolve",
    unit: "days",
    description: "",
  },
  row_dimension: dimension("category", "Problem"),
  column_dimension: dimension("month", "Month", true),
  columns: [
    { key: "2026-10", label: "2026-10", total: 4 },
    { key: "2026-11", label: "2026-11", total: 6.5 },
  ],
  rows: [
    { key: "c1", label: "Plumbing", total: 5.3, values: [4, 8] },
    { key: "c2", label: "Wiring", total: 5, values: [null, 5] },
  ],
  total: 5.2,
  row_count: 2,
  column_count: 2,
  room_label: null,
  sql: null,
};

describe("PivotTable", () => {
  it("shows the totals of the data on both sides", () => {
    render(<PivotTable title="Speed" result={pivot} />);

    const table = screen.getByRole("table", { name: "Speed" });
    const texts = within(table)
      .getAllByRole("row")
      .map((r) => [...r.children].map((c) => c.textContent));
    expect(texts[0].slice(-1)).toEqual(["Total"]);
    expect(texts[1]).toEqual(["Plumbing", "4 days", "8 days", "5.3 days"]);
    expect(texts[2]).toEqual(["Wiring", "–", "5 days", "5 days"]);
    expect(texts[3]).toEqual(["Total", "4 days", "6.5 days", "5.2 days"]);
  });

  it("leaves out totals that would have no meaning", () => {
    const backlog: ExploreResult = {
      ...pivot,
      total: null,
      rows: pivot.rows.map((r) => ({ ...r, total: null })),
    };
    render(<PivotTable title="Backlog" result={backlog} />);

    expect(screen.queryByRole("columnheader", { name: "Total" })).toBeNull();
    expect(screen.getByRole("rowheader", { name: "Total" })).toBeVisible();
  });

  it("opens a row for drilling down, by keyboard as well", async () => {
    const onSelectRow = vi.fn();
    render(
      <PivotTable title="Speed" result={pivot} onSelectRow={onSelectRow} />,
    );

    await userEvent.tab();
    await userEvent.keyboard("{Enter}");

    expect(onSelectRow).toHaveBeenCalledWith("c1");
  });
});

describe("explorer results", () => {
  const months: ExploreResult = {
    ...pivot,
    row_dimension: dimension("month", "Month", true),
    column_dimension: null,
    columns: [],
    rows: [{ key: "2026-11", label: "2026-11", total: 3, values: [] }],
    row_count: 5,
    column_count: 0,
  };

  it("names periods in words, except where the chart does it", () => {
    expect(asTable(months).rows[0].label).toBe("Nov 2026");
    expect(asTable(months, { words: false }).rows[0].label).toBe("2026-11");
    expect(asMatrix(pivot).columns[0].label).toBe("Oct 2026");
  });

  it("says when something was left out", () => {
    expect(cutNote(pivot)).toBeUndefined();
    expect(cutNote(months)).toMatch(/^Showing the latest 1 of 5 rows\./);
  });
});
