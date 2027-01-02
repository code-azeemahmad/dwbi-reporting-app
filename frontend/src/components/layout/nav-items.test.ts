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

describe("analytics link", () => {
  const hrefs = (role: RoleName) =>
    navGroupsFor(user(role)).flatMap((g) => g.items.map((i) => i.href));

  it("is shown to chairmen and administrators, never to teachers", () => {
    expect(hrefs("chairman")).toContain("/analytics");
    expect(hrefs("system_admin")).toContain("/analytics");
    expect(hrefs("teacher")).not.toContain("/analytics");
  });
});

describe("maintenance officer", () => {
  it("gets their jobs, and neither reporting nor analytics", () => {
    const [work] = navGroupsFor(user("maintenance_officer"));
    expect(work.items.map((i) => i.label)).toEqual([
      "Dashboard",
      "My jobs",
      "Notifications",
    ]);
  });
});

describe("pageLabelFor", () => {
  const chairman = user("chairman");

  it("names the current page from the nav", () => {
    expect(pageLabelFor(chairman, "/issues")).toBe("All issues");
    expect(pageLabelFor(chairman, "/notifications")).toBe("Notifications");
  });

  it("calls an issue's own page 'Issue'", () => {
    expect(pageLabelFor(chairman, "/issues/abc")).toBe("Issue");
  });

  it("names an issue's page for people without the list of all issues", () => {
    expect(pageLabelFor(user("teacher"), "/issues/abc")).toBe("Issue");
    expect(pageLabelFor(user("teacher"), "/issues/new")).toBe(
      "Report an issue",
    );
  });

  it("names the account page", () => {
    expect(pageLabelFor(chairman, "/account")).toBe("Account");
  });

  it("returns undefined for unknown pages", () => {
    expect(pageLabelFor(chairman, "/somewhere")).toBeUndefined();
  });
});
