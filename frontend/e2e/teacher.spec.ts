import { expect, test } from "@playwright/test";

import {
  DEMO_BUILDING,
  DEMO_DEPARTMENT,
  NOT_FOUND_MESSAGE,
  PNG,
  apiAs,
  createIssue,
  getJson,
  setStatus,
  signIn,
  uniqueTitle,
} from "./helpers";

test.describe("Teacher", () => {
  test("submits an issue with two photos through the form", async ({
    page,
  }) => {
    const title = uniqueTitle("Flickering projector");
    await signIn(page, "teacher");
    await page.goto("/issues/new");

    await page.getByLabel("Category").selectOption({ label: "Lighting" });
    await page.getByLabel("Priority").selectOption("high");
    await page.getByLabel("Title").fill(title);
    await page
      .getByLabel("Description")
      .fill("The projector light flickers during lectures.");
    await page
      .getByLabel("Department", { exact: true })
      .selectOption({ label: DEMO_DEPARTMENT });
    await page
      .getByLabel("Building", { exact: true })
      .selectOption({ label: DEMO_BUILDING });
    const floor = page.getByLabel("Floor", { exact: true });
    await expect(floor.locator("option")).not.toHaveCount(1);
    await floor.selectOption({ index: 1 });
    await page.locator("#image-input").setInputFiles([
      { name: "one.png", mimeType: "image/png", buffer: PNG },
      { name: "two.png", mimeType: "image/png", buffer: PNG },
    ]);
    await expect(page.getByText("Uploaded", { exact: true })).toHaveCount(2);

    await page.getByRole("button", { name: "Submit issue" }).click();
    await expect(page).toHaveURL(/\/issues\/[0-9a-f-]{36}$/);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();

    const issueId = page.url().split("/").pop() as string;
    const teacher = await apiAs("teacher");
    const images = await getJson<unknown[]>(
      teacher,
      `issues/${issueId}/images`,
    );
    expect(images).toHaveLength(2);
  });

  test("sees the status of their own report change", async ({ page }) => {
    const teacher = await apiAs("teacher");
    const issue = await createIssue(teacher, uniqueTitle("Broken chair"));
    const officer = await apiAs("officer");
    await setStatus(officer, issue.id, "under_review");

    await signIn(page, "teacher");
    await page.goto(`/issues/${issue.id}`);
    await expect(
      page.getByRole("heading", { name: issue.title }),
    ).toBeVisible();
    await expect(page.getByText("Under review").first()).toBeVisible();
  });

  test("cannot open another teacher's private report", async ({ page }) => {
    const teacher = await apiAs("teacher");
    const issue = await createIssue(teacher, uniqueTitle("Leaking tap"));

    await signIn(page, "teacher2");
    await page.goto(`/issues/${issue.id}`);
    await expect(page.getByText(NOT_FOUND_MESSAGE)).toBeVisible();
    await expect(page.getByText(issue.title)).toHaveCount(0);

    const teacher2 = await apiAs("teacher2");
    const res = await teacher2.get(`issues/${issue.id}`);
    expect(res.status()).toBe(404);
  });
});
