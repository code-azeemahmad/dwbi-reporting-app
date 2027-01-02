import { expect, test, type Browser, type Page } from "@playwright/test";

import {
  NOT_FOUND_MESSAGE,
  apiAs,
  createIssue,
  issueStatus,
  sentToMaintenance,
  setStatus,
  signIn,
  uniqueTitle,
  type Persona,
} from "./helpers";

async function personaPage(browser: Browser, persona: Persona): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await signIn(page, persona);
  return page;
}

/** Press an action on the issue page, fill in its dialog, and confirm. */
async function act(
  page: Page,
  action: string,
  toast: string,
  fields: Record<string, string> = {},
) {
  await page.getByRole("button", { name: action, exact: true }).click();
  const dialog = page.getByRole("dialog");
  for (const [label, value] of Object.entries(fields))
    await dialog.getByLabel(label).fill(value);
  await dialog.getByRole("button", { name: action, exact: true }).click();
  // The history can hold the same words.
  const messages = page.getByRole("region", { name: /Notifications/ });
  await expect(messages.getByText(toast)).toBeVisible();
  await expect(dialog).toBeHidden();
}

test("an issue goes through the maintenance officer and back", async ({
  browser,
}) => {
  const teacher = await apiAs("teacher");
  const setup = await apiAs("chairman");
  const issue = await createIssue(teacher, uniqueTitle("Broken ceiling fan"));
  await setStatus(setup, issue.id, "under_review");
  await setStatus(setup, issue.id, "approved");

  // 1. The chairman sends it, with instructions for the officer only.
  const chairman = await personaPage(browser, "chairman");
  await chairman.goto(`/issues/${issue.id}`);
  await act(
    chairman,
    "Send to maintenance",
    "Sent to Demo Maintenance Officer",
    { "Instructions (optional)": "Bring the long ladder" },
  );

  // 2. The officer finds it, allocates workers and reports progress.
  const officer = await personaPage(browser, "maintenance");
  await officer.goto("/issues");
  await expect(
    officer.getByRole("heading", { level: 1, name: "My jobs" }),
  ).toBeVisible();
  await officer.getByRole("link", { name: issue.title }).first().click();
  await expect(officer.getByText("Bring the long ladder")).toBeVisible();
  await act(officer, "Start work", "Issue is now in progress", {
    "Number of workers": "3",
  });
  await officer.getByLabel("Number of workers").fill("4");
  await officer
    .getByLabel("Progress note (optional)")
    .fill("The motor is replaced");
  await officer.getByRole("button", { name: "Send update" }).click();
  await expect(officer.getByText("The chairman has been told")).toBeVisible();

  // 3. The chairman sees the progress.
  await chairman.reload();
  const card = chairman.getByRole("region", { name: "Maintenance" });
  await expect(card.getByText("4", { exact: true })).toBeVisible();
  await expect(chairman.getByText("The motor is replaced")).toBeVisible();
  await expect(chairman.getByText("Workers changed from 3 to 4")).toBeVisible();

  // 4. The officer finishes and the chairman closes.
  await act(officer, "Mark resolved", "Issue is now resolved");
  await chairman.reload();
  await act(chairman, "Close issue", "Issue is now closed");
  expect(await issueStatus(teacher, issue.id)).toBe("closed");

  // The reporter sees who repaired it, but not what the two said to each other.
  const reporter = await personaPage(browser, "teacher");
  await reporter.goto(`/issues/${issue.id}`);
  await expect(
    reporter.getByText("Demo Maintenance Officer").first(),
  ).toBeVisible();
  await expect(reporter.getByText("The motor is replaced")).toHaveCount(0);
  await expect(reporter.getByText("Bring the long ladder")).toHaveCount(0);
});

test("a returned issue leaves the officer's desk", async ({ browser }) => {
  const chairman = await apiAs("chairman");
  const issue = await sentToMaintenance("Leaking roof");

  const officer = await personaPage(browser, "maintenance");
  await officer.goto(`/issues/${issue.id}`);
  const back = officer.getByRole("button", { name: "Return to chairman" });
  await back.click();
  await officer.locator("#transition-reason").fill("Needs a roofing company");
  await officer
    .getByRole("dialog")
    .getByRole("button", { name: "Return to chairman" })
    .click();
  await expect(
    officer.getByText(`${issue.issue_number} is back with the chairman`),
  ).toBeVisible();
  await expect(
    officer.getByRole("heading", { level: 1, name: "My jobs" }),
  ).toBeVisible();
  expect(await issueStatus(chairman, issue.id)).toBe("approved");
  await officer.goto(`/issues/${issue.id}`);
  await expect(officer.getByText(NOT_FOUND_MESSAGE)).toBeVisible();
});
