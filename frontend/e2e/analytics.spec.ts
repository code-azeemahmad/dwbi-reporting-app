import { expect, test, type Page } from "@playwright/test";

import { apiAs, DEMO_DEPARTMENT, getJson, signIn } from "./helpers";

/** Exists only in the E2E warehouse (backend/scripts/e2e_warehouse.py). */
const OTHER_DEPARTMENT = "Astronomy Department";
const OTHER_BUILDING = "Observatory";

const tab = (page: Page, name: string) => page.getByRole("tab", { name });

async function openAnalytics(page: Page) {
  await page
    .getByRole("navigation", { name: "Main" })
    .getByRole("link", { name: "Analytics" })
    .click();
  await expect(page.getByRole("heading", { name: "Analytics" })).toBeVisible();
  await expect(page.getByText("Data as of")).toBeVisible();
}

test("a chairman explores their own department and never sees another", async ({
  page,
}) => {
  await signIn(page, "chairman");
  await openAnalytics(page);

  await expect(page.getByText("Includes sample data")).toBeVisible();
  await expect(tab(page, "Departments")).toHaveCount(0);
  await expect(tab(page, "Data pipeline")).toHaveCount(0);

  for (const name of ["Classrooms", "Problems", "Performance", "Costs"]) {
    await tab(page, name).click();
    await expect(tab(page, name)).toHaveAttribute("data-state", "active");
    await expect(page.getByRole("listitem").first()).toBeVisible();
    await expect(page.locator("#main")).not.toContainText(OTHER_DEPARTMENT);
    await expect(page.locator("#main")).not.toContainText(OTHER_BUILDING);
  }
});

test("filters change the figures, live in the address, and can be cleared", async ({
  page,
}) => {
  await signIn(page, "chairman");
  await openAnalytics(page);
  await tab(page, "Problems").click();
  const priorities = page.getByRole("region", { name: "Issues by priority" });
  await expect(priorities.getByRole("listitem")).toHaveCount(4);

  await page.getByLabel("Priority", { exact: true }).selectOption("critical");

  await expect(page).toHaveURL(/tab=problems.*priority=critical/);
  await expect(priorities.getByRole("listitem")).toHaveCount(1);

  await page.reload();
  await expect(priorities.getByRole("listitem")).toHaveCount(1);

  await page.getByRole("button", { name: "Clear" }).click();
  await expect(priorities.getByRole("listitem")).toHaveCount(4);
});

test("a chart can be read as a table and downloaded as CSV", async ({
  page,
}) => {
  await signIn(page, "chairman");
  await page.goto("/analytics?tab=classrooms");
  const rooms = page.getByRole("region", {
    name: "Rooms with the most issues",
  });

  await rooms.getByRole("button", { name: "Show table" }).click();
  await expect(
    rooms.getByRole("columnheader", { name: "Repair cost" }),
  ).toBeVisible();

  const [file] = await Promise.all([
    page.waitForEvent("download"),
    rooms.getByRole("button", { name: /Download/ }).click(),
  ]);
  expect(file.suggestedFilename()).toBe(
    "by-room-2026-12-20-includes-sample-data.csv",
  );
});

test("an administrator compares departments and drills into one", async ({
  page,
}) => {
  await signIn(page, "admin");
  await openAnalytics(page);
  await tab(page, "Departments").click();
  const ranking = page.getByRole("region", { name: "Issues by department" });
  await expect(ranking).toContainText(OTHER_DEPARTMENT);
  await expect(ranking).toContainText(DEMO_DEPARTMENT);

  await ranking.getByRole("button", { name: OTHER_DEPARTMENT }).click();

  await expect(tab(page, "Classrooms")).toHaveAttribute("data-state", "active");
  await expect(
    page.getByRole("region", { name: "Rooms with the most issues" }),
  ).toContainText(OTHER_BUILDING);
  await expect(page.getByLabel("Department", { exact: true })).toHaveValue(
    /[0-9a-f-]{36}/,
  );

  // From one department straight to another, without going back to all of them.
  await page
    .getByLabel("Department", { exact: true })
    .selectOption({ label: DEMO_DEPARTMENT });
  await expect(page.locator("#main")).not.toContainText(OTHER_BUILDING);

  await tab(page, "Data pipeline").click();
  await expect(page.getByText("Data tests passed")).toBeVisible();
  await expect(page.getByText("Failed tests")).toBeVisible();
});

test("the printed page keeps its charts and drops the controls", async ({
  page,
}) => {
  await signIn(page, "chairman");
  await openAnalytics(page);
  await page.emulateMedia({ media: "print" });

  await expect(page.getByRole("group", { name: "Filters" })).toBeHidden();
  await expect(page.getByRole("navigation", { name: "Main" })).toBeHidden();
  const chart = page.locator(".recharts-wrapper > svg").first();
  const box = await chart.boundingBox();
  expect(box?.width).toBeGreaterThan(300);
  expect(box?.height).toBeGreaterThan(100);
});

test("a teacher has no analytics, in the menu or by address", async ({
  page,
}) => {
  await signIn(page, "teacher");
  await expect(page.getByRole("link", { name: "Analytics" })).toHaveCount(0);
  await page.goto("/analytics");
  await expect(
    page.getByText("Analytics is for chairmen and administrators"),
  ).toBeVisible();
});

test("the API refuses what the page does not offer", async () => {
  const admin = await apiAs("admin");
  const choices = await getJson<{
    departments: { key: string; label: string }[];
  }>(admin, "analytics/filters");
  const other = choices.departments.find((d) => d.label === OTHER_DEPARTMENT);
  const chairman = await apiAs("chairman");
  const teacher = await apiAs("teacher");

  const status = async (path: string, ctx = chairman) =>
    (await ctx.get(`analytics/${path}`)).status();

  expect(await status(`overview?department_id=${other?.key}`)).toBe(403);
  expect(await status("departments")).toBe(403);
  expect(await status("pipeline")).toBe(403);
  expect(await status("export/by_department")).toBe(403);
  expect(await status("overview", teacher)).toBe(403);
});
