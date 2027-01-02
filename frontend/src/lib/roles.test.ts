import { describe, expect, it } from "vitest";

import type { Me } from "@/types/api";

import { dashboardsFor, departmentsWith, hasRole } from "./roles";

const me: Me = {
  id: "u1",
  full_name: "A",
  email: "a@example.edu",
  is_active: true,
  roles: [
    { role: "teacher", department_id: "d1", department_name: "CSE" },
    { role: "chairman", department_id: "d2", department_name: "EEE" },
  ],
};

describe("role helpers", () => {
  it("detects roles", () => {
    expect(hasRole(me, "chairman")).toBe(true);
    expect(hasRole(me, "system_admin")).toBe(false);
  });

  it("lists departments for roles", () => {
    expect(departmentsWith(me, "teacher", "chairman")).toEqual([
      { id: "d1", name: "CSE" },
      { id: "d2", name: "EEE" },
    ]);
  });

  it("gives a maintenance officer their own dashboard", () => {
    const officer = {
      ...me,
      roles: [
        {
          role: "maintenance_officer" as const,
          department_id: null,
          department_name: null,
        },
      ],
    };
    expect(dashboardsFor(officer)).toEqual(["maintenance"]);
  });

  it("orders dashboards most senior first", () => {
    expect(dashboardsFor(me)).toEqual(["chairman", "management", "teacher"]);
  });
});
