import { expect, test, type Browser, type Page } from "@playwright/test";

import {
  DEMO_BUILDING,
  DEMO_DEPARTMENT,
  apiAs,
  issueStatus,
  signIn,
  uniqueTitle,
  type Persona,
} from "./helpers";

/**
 * One critical issue handed from person to person, using only the app's own navigation:
 * teacher reports it, the convenience officer reviews it, the chairman approves it
 * (critical issues need the chairman, ADR-P004), the officer assigns it, and the
 * teacher sees the outcome. Each person has their own browser context.
 */

async function personaPage(browser: Browser, persona: Persona): Promise<Page> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await signIn(page, persona);
  return page;
}

/**
 * Follow a sidebar link and wait for that page's own heading. With cacheComponents,
 * Next keeps the previous page mounted but hidden; looking for links before the new
 * page has rendered can latch onto the old page's copy of the same link.
 */
async function nav(page: Page, label: string) {
  await page
    .getByRole("navigation", { name: "Main" })
    .getByRole("link", { name: label, exact: true })
    .click();
  await expect(
    page.getByRole("heading", { level: 1, name: label, exact: true }),
  ).toBeVisible();
}

async function confirmTransition(page: Page, action: string, toast: string) {
  await page.getByRole("button", { name: action, exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: action, exact: true }).click();
  await expect(page.getByText(toast)).toBeVisible();
  await expect(dialog).toBeHidden();
}

test("critical issue travels from teacher to officer to chairman and back", async ({
  browser,
}) => {
  const title = uniqueTitle("Exposed live wire");

  // 1. Teacher reports a critical issue through the form.
  const teacher = await personaPage(browser, "teacher");
  await nav(teacher, "Report an issue");
  await teacher
    .getByLabel("Category")
    .selectOption({ label: "Wiring / Electrical" });
  await teacher.getByLabel("Priority").selectOption("critical");
  await teacher.getByLabel("Title").fill(title);
  await teacher
    .getByLabel("Description")
    .fill("Bare wire hanging from the ceiling panel near the door.");
  await teacher
    .getByLabel("Department", { exact: true })
    .selectOption({ label: DEMO_DEPARTMENT });
  await teacher
    .getByLabel("Building", { exact: true })
    .selectOption({ label: DEMO_BUILDING });
  const floor = teacher.getByLabel("Floor", { exact: true });
  await expect(floor.locator("option")).not.toHaveCount(1);
  await floor.selectOption({ index: 1 });
  await teacher.getByRole("button", { name: "Submit issue" }).click();
  await expect(teacher).toHaveURL(/\/issues\/[0-9a-f-]{36}$/);
  const issueId = teacher.url().split("/").pop() as string;
  await expect(teacher.getByRole("heading", { name: title })).toBeVisible();
  await expect(teacher.getByText("Submitted").first()).toBeVisible();

  // The report is listed under the teacher's own reports.
  await nav(teacher, "My reports");
  await expect(teacher.getByRole("link", { name: title })).toBeVisible();

  // 2. Officer finds it in All issues and starts the review.
  const officer = await personaPage(browser, "officer");
  await nav(officer, "All issues");
  await officer.getByRole("link", { name: title }).click();
  await expect(officer).toHaveURL(new RegExp(`/issues/${issueId}$`));
  await confirmTransition(officer, "Start review", "Issue is now under review");

  // A critical issue cannot be approved by the officer: only the chairman can.
  await expect(
    officer.getByRole("button", { name: "Approve", exact: true }),
  ).toHaveCount(0);
  await expect(
    officer.getByRole("button", { name: "Reject", exact: true }),
  ).toBeVisible();
  await expect(
    officer.getByText("Needs the chairman's approval."),
  ).toBeVisible();

  // 3. Chairman is notified, opens the issue from Notifications and approves it.
  const chairman = await personaPage(browser, "chairman");
  await nav(chairman, "Notifications");
  await chairman
    .getByRole("link", { name: /^Approval required/ })
    .first()
    .click();
  await expect(chairman).toHaveURL(new RegExp(`/issues/${issueId}$`));
  await expect(chairman.getByRole("heading", { name: title })).toBeVisible();
  await confirmTransition(chairman, "Approve", "Issue is now approved");

  // 4. Officer reloads the issue, now approved, and assigns maintenance staff.
  await officer.reload();
  await expect(officer.getByText("Approved").first()).toBeVisible();
  const staff = officer.getByLabel("Staff member");
  await expect(staff.locator("option")).not.toHaveCount(1);
  await staff.selectOption({ index: 1 });
  await officer.getByRole("button", { name: "Assign", exact: true }).click();
  await expect(officer.getByText("Issue assigned")).toBeVisible();

  // 5. Teacher sees the changes in Notifications and the final status on the issue.
  await nav(teacher, "Notifications");
  await expect(
    teacher.getByRole("link", { name: /is now under review/ }).first(),
  ).toBeVisible();
  await teacher.goto(`/issues/${issueId}`);
  await expect(teacher.getByText("Assigned").first()).toBeVisible();

  // The server agrees, and the history records every step in order.
  const api = await apiAs("officer");
  expect(await issueStatus(api, issueId)).toBe("assigned");
  const history = (await (
    await api.get(`issues/${issueId}/history`)
  ).json()) as { new_status: string }[];
  expect(history.map((h) => h.new_status)).toEqual([
    "submitted",
    "under_review",
    "approved",
    "assigned",
  ]);

  for (const page of [teacher, officer, chairman]) {
    await page.context().close();
  }
});
