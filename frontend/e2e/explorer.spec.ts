import { expect, test, type Page } from "@playwright/test";

import { apiAs, signIn } from "./helpers";

/** Exists only in the E2E warehouse (backend/scripts/e2e_warehouse.py). */
const OTHER_DEPARTMENT = "Astronomy Department";
const OTHER_BUILDING = "Observatory";

const chart = (page: Page, name: string) =>
  page.getByRole("region", { name, exact: true });
const button = (page: Page, name: string | RegExp) =>
  page
    .getByRole("group", { name: "OLAP operations" })
    .getByRole("button", { name });

test("an administrator drills from the university to a room and back", async ({
  page,
}) => {
  await signIn(page, "admin");
  await page.goto("/analytics?tab=explorer&rows=department");

  await chart(page, "Issues by department")
    .getByRole("button", { name: OTHER_DEPARTMENT })
    .click();
  await chart(page, "Issues by building")
    .getByRole("button", { name: OTHER_BUILDING })
    .first()
    .click();
  await expect(chart(page, "Issues by room")).toContainText("Dome 1");
  await expect(page.getByText("Dice", { exact: true })).toBeVisible();

  // The whole view is in the address: it survives a reload.
  await page.reload();
  await expect(chart(page, "Issues by room")).toContainText("Dome 1");

  await button(page, "Roll up to building").click();
  await expect(page.getByText("Slice", { exact: true })).toBeVisible();
  await button(page, "Roll up to department").click();
  await expect(chart(page, "Issues by department")).toContainText(
    OTHER_DEPARTMENT,
  );
  await expect(button(page, /^Roll up/)).toBeDisabled();
});

test("a question can be pivoted, read as SQL and downloaded", async ({
  page,
}) => {
  await signIn(page, "admin");
  await page.goto("/analytics?tab=explorer");

  await page.getByLabel("Measure").selectOption({ label: "Repair cost" });
  await page.getByLabel("Split by (rows)").selectOption({ label: "Vendor" });
  await page.getByLabel("And by (columns)").selectOption({ label: "Year" });
  await page.getByLabel("Show as").selectOption({ label: "Pivot table" });
  const table = page.getByRole("table", {
    name: "Repair cost by vendor and year",
  });
  await expect(
    table.getByRole("rowheader", { name: "City Repairs" }),
  ).toBeVisible();
  await expect(table.getByRole("rowheader", { name: "Total" })).toBeVisible();

  await button(page, "Pivot").click();
  await expect(
    page
      .getByRole("table", { name: "Repair cost by year and vendor" })
      .getByRole("columnheader", { name: "City Repairs" }),
  ).toBeVisible();

  await page.getByText("Show SQL").click();
  await expect(page.getByLabel("SQL query")).toContainText("fct_work_order");

  const [file] = await Promise.all([
    page.waitForEvent("download"),
    chart(page, "Repair cost by year and vendor")
      .getByRole("button", { name: /Download/ })
      .click(),
  ]);
  expect(file.suggestedFilename()).toBe(
    "repair-cost-by-year-and-vendor-2026-12-20-includes-sample-data.csv",
  );
});

test("selecting a member of one chart filters the others", async ({ page }) => {
  await signIn(page, "chairman");
  await page.goto("/analytics?tab=explorer&rows=category");
  const priorities = chart(page, "Issues by priority");
  await expect(priorities.getByRole("listitem")).toHaveCount(4);

  await priorities.getByRole("button", { name: /Critical/ }).click();

  await expect(page).toHaveURL(/priority=critical/);
  await expect(page.getByText("Slice", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Priority", { exact: true })).toHaveValue(
    "critical",
  );
  await expect(priorities).toHaveCount(0);

  // A click on the line chart limits the page to that month.
  const months = chart(page, "Issues by month").locator(".recharts-surface");
  await months.first().click({ position: { x: 150, y: 100 } });
  await expect(page).toHaveURL(/date_from=20\d\d-\d\d-01/);
  await expect(page.getByText("Dice", { exact: true })).toBeVisible();
});

test("a chairman explores only their own department, without SQL", async ({
  page,
}) => {
  await signIn(page, "chairman");
  await page.goto(
    "/analytics?tab=explorer&rows=department&columns=vendor&measure=issues",
  );

  // The address asked for more than a chairman may see: the nearest allowed question opens.
  await expect(chart(page, "Issues by problem")).toBeVisible();
  await expect(
    page.getByLabel("Split by (rows)").getByRole("option", {
      name: "Department",
    }),
  ).toHaveCount(0);
  await page.getByLabel("Split by (rows)").selectOption({ label: "Building" });
  await expect(chart(page, "Issues by building")).toBeVisible();
  await expect(page.locator("#main")).not.toContainText(OTHER_BUILDING);
  await expect(page.getByText("Show SQL")).toHaveCount(0);

  const chairman = await apiAs("chairman");
  const response = await chairman.post("analytics/query", {
    data: { measure: "issues", rows: "department" },
  });
  expect(response.status()).toBe(403);
});

test("the monthly report covers the last full month and prints", async ({
  page,
}) => {
  await signIn(page, "chairman");
  await page.goto("/analytics?tab=monthly");

  await expect(
    page.getByRole("heading", { name: "Monthly report, Nov 2026" }),
  ).toBeVisible();
  await expect(
    page.getByText(/issues were reported in Nov 2026/),
  ).toBeVisible();
  await expect(page.locator("#main")).not.toContainText(OTHER_DEPARTMENT);

  await page.getByLabel("Month", { exact: true }).selectOption("2026-12");
  await expect(page).toHaveURL(/month=2026-12/);
  await expect(page.getByText("This month is not over yet")).toBeVisible();

  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("group", { name: "Report" })).toBeHidden();
  await expect(
    page.getByRole("heading", { name: "Monthly report, Dec 2026" }),
  ).toBeVisible();
});

test("printed tables fit the page", async ({ page }) => {
  await signIn(page, "admin");
  await page.goto("/analytics?tab=monthly");
  const table = page.getByRole("table", { name: "Departments" });
  await expect(table).toBeVisible();

  // Portrait A4 at 96 dpi, less the margins.
  await page.setViewportSize({ width: 718, height: 1000 });
  await page.emulateMedia({ media: "print" });

  const hidden = await table.evaluate((el) => {
    const frame = el.parentElement as HTMLElement;
    return (
      el.getBoundingClientRect().right - frame.getBoundingClientRect().right
    );
  });
  expect(hidden).toBeLessThanOrEqual(1);
});
