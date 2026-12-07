import { describe, expect, it } from "vitest";

import type { Me, RoleName } from "@/types/api";

import { navGroupsFor, pageLabelFor } from "./nav-items";

const user = (...roles: RoleName[]): Me => ({
  id: "u1",
  full_name: "A",
  email: "a@example.edu",
  is_active: true,
  roles: roles.map((role) => ({
    role,
    department_id: "d1",
    department_name: "CSE",
  })),
});

describe("navGroupsFor", () => {
  it("gives a teacher one Work group with reporting links", () => {
    const groups = navGroupsFor(user("teacher"));
    expect(groups.map((g) => g.label)).toEqual(["Work"]);
    expect(groups[0].items.map((i) => i.href)).toEqual([
      "/dashboard",
      "/issues/new",
      "/reports",
      "/notifications",
    ]);
  });

  it("puts admin configuration in its own group", () => {
    const groups = navGroupsFor(user("system_admin"));
    expect(groups.map((g) => g.label)).toEqual(["Work", "Administration"]);
    expect(groups[1].items.map((i) => i.href)).toEqual([
      "/admin/users",
      "/admin/organization",
      "/admin/categories",
    ]);
  });
});

describe("pageLabelFor", () => {
  const officer = user("convenience_officer");

  it("names the current page from the nav", () => {
    expect(pageLabelFor(officer, "/issues")).toBe("All issues");
    expect(pageLabelFor(officer, "/notifications")).toBe("Notifications");
  });

  it("calls an issue's own page 'Issue'", () => {
    expect(pageLabelFor(officer, "/issues/abc")).toBe("Issue");
  });

  it("returns undefined for pages outside the nav", () => {
    expect(pageLabelFor(user("teacher"), "/issues/abc")).toBeUndefined();
  });
});
