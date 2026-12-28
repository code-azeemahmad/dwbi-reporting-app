import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api-client";
import type { ReportMatrix, ReportMeta, ReportTable } from "@/types/analytics";

import { BarList } from "./bar-list";
import { DataNotice } from "./data-notice";
import { Heatmap } from "./heatmap";
import { byLayer, runOutcome } from "./pipeline-tab";
import { ReportError } from "./report-error";
import { isIsolated, nearestIndex } from "./time-charts";

const count = (name: string, label: string) => ({
  name,
  label,
  unit: "count" as const,
  description: "",
});

const rooms: ReportTable = {
  dimension: "Room",
  measures: [count("issues", "Issues"), count("open", "Open")],
  rows: [
    { key: "r1", label: "Main · 101", values: { issues: 30, open: 2 } },
    { key: "r2", label: "Main · 102", values: { issues: 10, open: 0 } },
  ],
};

const matrix: ReportMatrix = {
  row_dimension: "Room",
  column_dimension: "Problem",
  measure: count("issues", "Issues"),
  columns: [
    { key: "c1", label: "Plumbing" },
    { key: "c2", label: "Wiring" },
  ],
  rows: [{ key: "r1", label: "Main · 101", values: [4, 0] }],
};

const meta: ReportMeta = {
  data_as_of: "2026-12-20T12:00:00Z",
  data_date: "2026-12-20",
  target_days: 7,
  includes_sample_data: true,
  scope: "department",
  department_id: "d1",
  department_name: "Physics",
};

describe("BarList", () => {
  it("lists members with their values, and hides nothing behind colour", () => {
    render(<BarList title="Rooms" table={rooms} measure="issues" />);
    const items = screen.getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Main · 101");
    expect(items[0]).toHaveTextContent("30");
  });

  it("switches to a table with every measure", async () => {
    render(<BarList title="Rooms" table={rooms} measure="issues" />);
    await userEvent.click(screen.getByRole("button", { name: /show table/i }));
    const table = screen.getByRole("table");
    expect(
      within(table).getByRole("columnheader", { name: "Open" }),
    ).toBeInTheDocument();
  });

  it("lets a member be opened when the page can drill into it", async () => {
    const onSelect = vi.fn();
    render(
      <BarList
        title="Rooms"
        table={rooms}
        measure="issues"
        onSelect={onSelect}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: /Main · 102/ }));
    expect(onSelect).toHaveBeenCalledWith("r2");
  });

  it("says so when there is nothing to show", () => {
    render(
      <BarList title="Rooms" table={{ ...rooms, rows: [] }} measure="issues" />,
    );
    expect(screen.getByText(/nothing matches/i)).toBeInTheDocument();
  });
});

describe("Heatmap", () => {
  it("is a real table with row and column headings and visible numbers", () => {
    render(<Heatmap title="Rooms by problem" matrix={matrix} />);
    expect(
      screen.getByRole("columnheader", { name: "Plumbing" }),
    ).toBeInTheDocument();
    const row = screen.getByRole("row", { name: /Main · 101/ });
    expect(
      within(row)
        .getAllByRole("cell")
        .map((c) => c.textContent),
    ).toEqual(["4", "0"]);
  });
});

describe("DataNotice", () => {
  it("says how fresh the data is and that it includes sample data", () => {
    render(<DataNotice meta={meta} />);
    expect(screen.getByText(/data as of/i)).toBeInTheDocument();
    expect(screen.getByText(/includes sample data/i)).toBeInTheDocument();
  });

  it("names whose figures these are, on paper too", () => {
    const { rerender } = render(<DataNotice meta={meta} />);
    expect(screen.getByText("Physics")).toBeInTheDocument();
    rerender(
      <DataNotice
        meta={{ ...meta, scope: "university", department_name: null }}
      />,
    );
    expect(screen.getByText("Whole university")).toBeInTheDocument();
  });

  it("never calls a department without data the whole university", () => {
    render(<DataNotice meta={{ ...meta, department_name: null }} />);
    expect(screen.queryByText("Whole university")).not.toBeInTheDocument();
    expect(
      screen.getByText("This department (no data yet)"),
    ).toBeInTheDocument();
  });

  it("does not mention sample data once it is gone", () => {
    render(<DataNotice meta={{ ...meta, includes_sample_data: false }} />);
    expect(screen.queryByText(/sample data/i)).not.toBeInTheDocument();
  });
});

describe("ReportError", () => {
  it("explains a missing warehouse without alarming", () => {
    render(
      <ReportError
        error={new ApiError(503, "analytics_unavailable", "x")}
        onRetry={() => undefined}
      />,
    );
    expect(screen.getByText(/analytics is not available/i)).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /dashboard/i }),
    ).toBeInTheDocument();
  });
});

describe("byLayer", () => {
  const step = (layer: string, name: string) => ({
    layer,
    name,
    rows: 1,
    quarantined: 0,
    seconds: null,
  });

  it("groups tables by layer and keeps the pipeline's order", () => {
    const layers = byLayer([
      step("bronze", "a"),
      step("silver", "b"),
      step("bronze", "c"),
    ]);
    expect(layers.map((l) => [l.name, l.steps.length])).toEqual([
      ["bronze", 2],
      ["silver", 1],
    ]);
  });
});

describe("runOutcome", () => {
  const outcome = (status: "running" | "succeeded" | "failed", failures = 0) =>
    runOutcome({
      runs: [
        {
          run_id: "1",
          started_at: "",
          finished_at: null,
          status,
          error: null,
        },
      ],
      steps: [],
      tests_passed: 0,
      tests_failed: failures,
      failed_tests: [],
    }).tone;

  it("is green only for a finished run whose tests all passed", () => {
    expect(outcome("succeeded")).toBe("success");
    expect(outcome("running")).toBe("info");
    expect(outcome("failed")).toBe("danger");
    expect(outcome("succeeded", 1)).toBe("danger");
  });
});

describe("isIsolated", () => {
  const rows = [1, null, 3, 4].map((v, i) => ({
    key: String(i),
    label: String(i),
    values: { m: v },
  }));

  it("finds values a line would not show", () => {
    expect([0, 1, 2, 3].map((i) => isIsolated(rows, "m", i))).toEqual([
      true,
      false,
      false,
      false,
    ]);
  });
});

describe("nearestIndex", () => {
  const plot = { left: 100, width: 300 };

  it("finds the point under a click or tap", () => {
    expect(nearestIndex(100, plot, 4)).toBe(0);
    expect(nearestIndex(290, plot, 4)).toBe(2);
    expect(nearestIndex(400, plot, 4)).toBe(3);
  });

  it("stays on the chart, however short it is", () => {
    expect(nearestIndex(20, plot, 4)).toBe(0);
    expect(nearestIndex(900, plot, 4)).toBe(3);
    expect(nearestIndex(250, plot, 1)).toBe(0);
  });
});
