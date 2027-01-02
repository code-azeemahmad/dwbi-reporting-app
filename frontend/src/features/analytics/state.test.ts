import { describe, expect, it } from "vitest";

import type { Me, RoleName } from "@/types/api";

import {
  describeFilters,
  matchPeriod,
  parseState,
  patchParams,
  periodDates,
  tabsFor,
  withOwnDepartment,
} from "./state";

const user = (...roles: RoleName[]): Me => ({
  id: "u1",
  full_name: "A",
  email: "a@example.edu",
  is_active: true,
  roles: roles.map((role) => ({
    role,
    department_id: role === "system_admin" ? null : "d1",
    department_name: null,
  })),
});

describe("tabsFor", () => {
  it("gives a chairman the pages about one department", () => {
    expect(tabsFor(user("chairman")).map((t) => t.id)).toEqual([
      "overview",
      "classrooms",
      "problems",
      "performance",
      "costs",
      "explorer",
      "monthly",
    ]);
  });

  it("adds the department comparison and the data pipeline for an administrator", () => {
    const ids = tabsFor(user("system_admin")).map((t) => t.id);
    expect(ids).toContain("departments");
    expect(ids).toContain("pipeline");
  });

  it("gives a teacher nothing", () => {
    expect(tabsFor(user("teacher"))).toEqual([]);
  });
});

describe("parseState", () => {
  const tabs = tabsFor(user("chairman"));

  it("reads the tab and filters from the address", () => {
    const params = new URLSearchParams("tab=costs&priority=high&building=Main");
    expect(parseState(params, tabs)).toEqual({
      tab: "costs",
      filters: { priority: "high", building: "Main" },
    });
  });

  it("falls back to the first tab when the address names one the user lacks", () => {
    expect(parseState(new URLSearchParams("tab=pipeline"), tabs).tab).toBe(
      "overview",
    );
  });
});

describe("withOwnDepartment", () => {
  const asked = { department_id: "d2", priority: "high" };

  it("drops a department the chairman does not lead, keeping the rest", () => {
    expect(withOwnDepartment(asked, user("chairman"))).toEqual({
      priority: "high",
    });
  });

  it("lets an administrator open any department", () => {
    expect(withOwnDepartment(asked, user("system_admin"))).toEqual(asked);
  });
});

describe("patchParams", () => {
  it("sets and removes values", () => {
    const next = patchParams(new URLSearchParams("tab=costs&priority=high"), {
      priority: undefined,
      category_id: "c1",
    });
    expect(next.toString()).toBe("tab=costs&category_id=c1");
  });

  it("forgets the building when the department changes", () => {
    const next = patchParams(new URLSearchParams("building=Main"), {
      department_id: "d2",
    });
    expect(next.toString()).toBe("department_id=d2");
  });
});

describe("periods", () => {
  it("counts back from the day of the data, not from today", () => {
    expect(periodDates("30d", "2026-12-20")).toEqual({
      date_from: "2026-11-21",
      date_to: undefined,
    });
    expect(periodDates("year", "2026-12-20").date_from).toBe("2026-01-01");
  });

  it("recognises a preset in the address", () => {
    expect(matchPeriod({}, "2026-12-20")).toBe("all");
    expect(matchPeriod({ date_from: "2026-11-21" }, "2026-12-20")).toBe("30d");
    expect(
      matchPeriod(
        { date_from: "2026-11-21", date_to: "2026-12-01" },
        "2026-12-20",
      ),
    ).toBe("custom");
  });
});

describe("changing the department", () => {
  it("returns to its latest report, as its data may start later", () => {
    const params = new URLSearchParams("tab=monthly&month=2025-06");
    expect(
      patchParams(params, { department_id: "d2" }).get("month"),
    ).toBeNull();
  });
});

describe("a filter on one room", () => {
  it("ends when its building or department changes", () => {
    const params = new URLSearchParams("tab=explorer&room_id=r1&building=Main");
    expect(
      patchParams(params, { building: "Annex" }).get("room_id"),
    ).toBeNull();
    expect(
      patchParams(params, { department_id: "d2" }).get("room_id"),
    ).toBeNull();
    expect(patchParams(params, { priority: "high" }).get("room_id")).toBe("r1");
  });
});

describe("describeFilters", () => {
  it("puts the active filters into words for the printed page", () => {
    const text = describeFilters(
      { building: "Main", priority: "high", category_id: "c1" },
      { categories: [{ key: "c1", label: "Plumbing" }], departments: [] },
    );
    expect(text).toBe("Building: Main · Problem: Plumbing · Priority: High");
  });
});

describe("the room type filter", () => {
  it("is read from the address and put into words", () => {
    const { filters } = parseState(
      new URLSearchParams("tab=explorer&room_type=Lab"),
      [],
    );
    expect(filters).toEqual({ room_type: "Lab" });
    expect(describeFilters(filters, { categories: [], departments: [] })).toBe(
      "Room type: Lab",
    );
  });
});
