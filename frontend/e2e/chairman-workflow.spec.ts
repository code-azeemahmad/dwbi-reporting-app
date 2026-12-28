import { expect, test, type Page } from "@playwright/test";

import {
  apiAs,
  createIssue,
  getJson,
  issueStatus,
  signIn,
  uniqueTitle,
} from "./helpers";

async function transition(page: Page, action: string, toast: string) {
  await page.getByRole("button", { name: action, exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: action, exact: true }).click();
  await expect(page.getByText(toast)).toBeVisible();
  await expect(dialog).toBeHidden();
}

test.describe("Chairman workflow", () => {
  test("takes an issue from review to closed", async ({ page }) => {
    const teacher = await apiAs("teacher");
    const issue = await createIssue(teacher, uniqueTitle("Dead socket"));

    await signIn(page, "chairman");
    await page.goto(`/issues/${issue.id}`);
    await transition(page, "Start review", "Issue is now under review");
    await transition(page, "Approve", "Issue is now approved");

    // Starting work can name who does the repair; the reporter sees it in the history.
    const start = page.getByRole("button", { name: "Start work", exact: true });
    await start.click();
    const dialog = page.getByRole("dialog");
    await page.locator("#transition-reason").fill("Electrician: Mr. Aslam");
    await dialog
      .getByRole("button", { name: "Start work", exact: true })
      .click();
    await expect(page.getByText("Issue is now in progress")).toBeVisible();
    await expect(dialog).toBeHidden();
    await transition(page, "Mark resolved", "Issue is now resolved");
    await transition(page, "Close issue", "Issue is now closed");

    expect(await issueStatus(teacher, issue.id)).toBe("closed");
  });

  test("a priority change shows in the issue's history", async ({ page }) => {
    const teacher = await apiAs("teacher");
    const issue = await createIssue(teacher, uniqueTitle("Loose railing"));

    await signIn(page, "chairman");
    await page.goto(`/issues/${issue.id}`);
    await page.getByLabel("Priority").selectOption("critical");

    const history = page.getByRole("region", { name: "History" });
    await expect(
      history.getByText("Priority changed from Medium to Critical"),
    ).toBeVisible();
  });

  test("rejects an issue with a reason", async ({ page }) => {
    const teacher = await apiAs("teacher");
    const issue = await createIssue(
      teacher,
      uniqueTitle("Not a facility issue"),
    );

    await signIn(page, "chairman");
    await page.goto(`/issues/${issue.id}`);
    await transition(page, "Start review", "Issue is now under review");

    await page.getByRole("button", { name: "Reject", exact: true }).click();
    const dialog = page.getByRole("dialog");
    const confirm = dialog.getByRole("button", { name: "Reject", exact: true });
    await page.locator("#transition-reason").fill("Outside facility scope.");
    await confirm.click();
    await expect(page.getByText("Issue is now rejected")).toBeVisible();

    expect(await issueStatus(teacher, issue.id)).toBe("rejected");
  });

  test("private notes stay hidden from the reporter", async ({ page }) => {
    const teacher = await apiAs("teacher");
    const issue = await createIssue(teacher, uniqueTitle("Cracked window"));
    const internal = uniqueTitle("Private: check budget");
    const shared = uniqueTitle("We will fix this soon");

    await signIn(page, "chairman");
    await page.goto(`/issues/${issue.id}`);
    // The title comes from the client-side query, so the page is hydrated: typing
    // earlier can be lost and leave "Post comment" disabled.
    await expect(
      page.getByRole("heading", { name: issue.title }),
    ).toBeVisible();
    const post = async (text: string, visibility: string) => {
      await page.getByText(visibility, { exact: true }).click();
      await page.getByLabel("Add a comment").fill(text);
      await page.getByRole("button", { name: "Post comment" }).click();
      await expect(page.getByText(text)).toBeVisible();
    };
    await post(internal, "Chairman and admin");
    await post(shared, "Everyone on this issue");
    await expect(page.getByText("Private note")).toHaveCount(1);

    await page.context().clearCookies();
    await signIn(page, "teacher");
    await page.goto(`/issues/${issue.id}`);
    await expect(page.getByText(shared)).toBeVisible();
    await expect(page.getByText(internal)).toHaveCount(0);

    const comments = await getJson<{ content: string }[]>(
      teacher,
      `issues/${issue.id}/comments`,
    );
    expect(comments.map((c) => c.content)).toEqual([shared]);
  });
});
