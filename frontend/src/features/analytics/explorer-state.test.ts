import { describe, expect, it } from "vitest";

import type { ExplorerModel } from "@/types/analytics";

import {
  columnsFor,
  companions,
  drillInto,
  parseExplorer,
  rollUp,
  selectMember,
  sliceOrDice,
  viewsFor,
} from "./explorer-state";

const dim = (
  name: string,
  is_time = false,
  drill_to: string | null = null,
) => ({
  name,
  label: name,
  is_time,
  drill_to,
});
const measure = (name: string, dimensions: string[], needs: string[] = []) => ({
  name,
  label: name,
  unit: "count" as const,
  description: "",
  dimensions,
  needs,
});
const COMMON = ["year", "month", "day", "building", "room", "category"];
const model: ExplorerModel = {
  dimensions: [
    dim("year", true, "month"),
    dim("month", true, "day"),
    dim("week", true),
    dim("day", true),
    dim("department", false, "building"),
    dim("building", false, "room"),
    dim("room"),
    dim("category"),
    dim("priority"),
    dim("vendor"),
  ],
  measures: [
    measure("issues", ["department", ...COMMON, "priority"]),
    measure("repair_cost", ["department", ...COMMON, "vendor"]),
    measure("open_at_date", ["week", "day", "category"], ["week", "day"]),
    measure("rooms", ["building", "room"]),
  ],
};
const chairmanModel: ExplorerModel = {
  dimensions: model.dimensions.filter((d) => d.name !== "department"),
  measures: model.measures.map((m) => ({
    ...m,
    dimensions: m.dimensions.filter((d) => d !== "department"),
  })),
};
const parse = (query: string, m = model) =>
  parseExplorer(new URLSearchParams(query), m);

describe("parseExplorer", () => {
  it("reads a view from the address", () => {
    expect(
      parse("measure=repair_cost&rows=vendor&columns=year&view=table"),
    ).toMatchObject({
      measure: "repair_cost",
      rows: "vendor",
      columns: "year",
      view: "table",
    });
  });

  it("starts with issues by problem", () => {
    expect(parse("")).toMatchObject({
      measure: "issues",
      rows: "category",
      columns: undefined,
      view: "bar",
    });
  });

  it("replaces what the model does not allow instead of asking for it", () => {
    expect(parse("measure=secret&rows=password")).toMatchObject({
      measure: "issues",
      rows: "category",
    });
    expect(parse("measure=issues&rows=vendor").rows).toBe("category");
    expect(parse("rows=month&columns=month").columns).toBeUndefined();
    expect(parse("measure=rooms&rows=month").rows).toBe("building");
    expect(parse("rows=department", chairmanModel).rows).toBe("category");
  });

  it("adds weeks to a backlog, which has no meaning without a date", () => {
    expect(parse("measure=open_at_date&rows=category")).toMatchObject({
      rows: "category",
      columns: "week",
      view: "heatmap",
    });
    expect(parse("measure=open_at_date&rows=week").columns).toBeUndefined();
  });

  it("gives a backlog one date, never weeks and days together", () => {
    const view = parse("measure=open_at_date&rows=week&columns=day");
    expect(view.columns).toBeUndefined();
    const backlog = model.measures[2];
    expect(columnsFor(backlog, "week")).toEqual(["category"]);
    expect(columnsFor(backlog, "category")).toEqual(["week", "day"]);
  });

  it("offers only charts that suit the question", () => {
    expect(viewsFor(true, false)).toEqual(["line", "bar", "table"]);
    expect(viewsFor(false, false)).toEqual(["bar", "table"]);
    expect(viewsFor(true, true)).toEqual(["heatmap", "table"]);
    expect(parse("rows=category&view=line").view).toBe("bar");
  });
});

describe("drilling down", () => {
  it("goes from a year to its months, and from a month to its days", () => {
    expect(drillInto(parse("rows=year"), model, "2026", {})).toEqual({
      date_from: "2026-01-01",
      date_to: "2026-12-31",
      rows: "month",
    });
    expect(drillInto(parse("rows=month"), model, "2028-02", {})).toEqual({
      date_from: "2028-02-01",
      date_to: "2028-02-29",
      rows: "day",
    });
  });

  it("goes from a department to its buildings to their rooms", () => {
    expect(drillInto(parse("rows=department"), model, "d1", {})).toEqual({
      department_id: "d1",
      rows: "building",
    });
    expect(drillInto(parse("rows=building"), model, "Main", {})).toEqual({
      building: "Main",
      rows: "room",
    });
  });

  it("only filters at the lowest level", () => {
    expect(drillInto(parse("rows=room"), model, "r1", {})).toEqual({
      room_id: "r1",
    });
    expect(drillInto(parse("rows=category"), model, "c1", {})).toEqual({
      category_id: "c1",
    });
  });

  it("does not put the same dimension on both sides", () => {
    expect(
      drillInto(parse("rows=year&columns=month"), model, "2026", {}),
    ).toEqual({
      date_from: "2026-01-01",
      date_to: "2026-12-31",
    });
  });

  it("offers nothing where a member cannot be a filter", () => {
    expect(
      drillInto(parse("measure=repair_cost&rows=vendor"), model, "Fixer", {}),
    ).toBeUndefined();
  });
});

describe("dates the reader chose", () => {
  const chosen = { date_from: "2026-03-15", date_to: "2026-06-10" };

  it("are narrowed by a selected period, never widened", () => {
    expect(
      drillInto(parse("rows=month"), model, "2026-03", chosen),
    ).toMatchObject({ date_from: "2026-03-15", date_to: "2026-03-31" });
    expect(selectMember("month", "2026-06", chosen)).toEqual({
      date_from: "2026-06-01",
      date_to: "2026-06-10",
    });
    expect(selectMember("year", "2026", chosen)).toEqual(chosen);
  });
});

describe("rolling up", () => {
  it("undoes a drill-down through time, one level at a time", () => {
    const month = { date_from: "2026-11-01", date_to: "2026-11-30" };
    const year = { date_from: "2026-01-01", date_to: "2026-12-31" };
    expect(rollUp(parse("rows=day"), model, month)).toEqual({
      rows: "month",
      ...year,
    });
    expect(rollUp(parse("rows=month"), model, year)).toEqual({
      rows: "year",
      date_from: undefined,
      date_to: undefined,
    });
  });

  it("keeps dates the reader chose themselves", () => {
    const chosen = { date_from: "2026-03-05", date_to: "2026-06-10" };
    expect(rollUp(parse("rows=month"), model, chosen)).toEqual({
      rows: "year",
    });
  });

  it("goes back from rooms to buildings to departments", () => {
    expect(rollUp(parse("rows=room"), model, { building: "Main" })).toEqual({
      rows: "building",
      building: undefined,
    });
    expect(
      rollUp(parse("rows=building"), model, { department_id: "d1" }),
    ).toEqual({ rows: "department", department_id: undefined });
  });

  it("stops at the top, and at a chairman's own department", () => {
    expect(rollUp(parse("rows=year"), model, {})).toBeUndefined();
    expect(
      rollUp(parse("rows=building", chairmanModel), chairmanModel, {}),
    ).toBeUndefined();
  });
});

describe("the operation in use", () => {
  it("calls one filter a slice and several a dice", () => {
    expect(sliceOrDice({})).toBeUndefined();
    expect(sliceOrDice({ building: "Main" })).toBe("Slice");
    // A period is one filter, although it has two ends.
    expect(
      sliceOrDice({ date_from: "2026-01-01", date_to: "2026-12-31" }),
    ).toBe("Slice");
    expect(sliceOrDice({ building: "Main", priority: "high" })).toBe("Dice");
  });
});

describe("companions", () => {
  it("shows the measure in other ways", () => {
    expect(companions(parse("rows=category"), model, {})).toEqual([
      "month",
      "department",
      "building",
    ]);
  });

  it("leaves out what a filter has fixed to one member", () => {
    expect(
      companions(parse("rows=month"), model, {
        category_id: "c1",
        department_id: "d1",
      }),
    ).toEqual(["building", "priority"]);
  });

  it("shows a backlog only over time", () => {
    const state = parse("measure=open_at_date&rows=category&columns=day");
    expect(companions(state, model, {})).toEqual(["week"]);
  });
});
