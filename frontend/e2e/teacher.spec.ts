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

  test("cannot put more than three files on an issue", async ({ page }) => {
    const picture = (name: string) => ({
      name,
      mimeType: "image/png",
      buffer: PNG,
    });
    const teacher = await apiAs("teacher");
    const issue = await createIssue(teacher, uniqueTitle("Broken blinds"));
    await signIn(page, "teacher");
    await page.goto(`/issues/${issue.id}`);

    await page
      .locator("#image-input")
      .setInputFiles(["1.png", "2.png", "3.png", "4.png"].map(picture));
    await expect(
      page.getByText("4.png: not added, at most 3 files per issue"),
    ).toBeVisible();
    await expect(page.getByText("Uploaded", { exact: true })).toHaveCount(3);
    await page.getByRole("button", { name: "Attach 3 files" }).click();

    await expect(
      page.getByText("This issue has the maximum of 3 files."),
    ).toBeVisible();
    await expect(page.getByRole("button", { name: "Add photos" })).toBeHidden();
  });

  test("gets ready-made text from the category and keeps their edits", async ({
    page,
  }) => {
    const title = uniqueTitle("Lights out in N4");
    const lightingText =
      "One or more lights here are not working or are flickering. Please repair or replace them.";
    await signIn(page, "teacher");
    await page.goto("/issues/new");
    const titleBox = page.getByLabel("Title");
    const descriptionBox = page.getByLabel("Description");

    await page.getByLabel("Category").selectOption({ label: "Cleanliness" });
    await expect(titleBox).toHaveValue("Area needs cleaning");
    await expect(descriptionBox).toHaveValue(/This area needs cleaning/);
    await expect(
      page.getByText("Ready-made text for Cleanliness."),
    ).toBeVisible();

    // An edited title survives a category change; the untouched description follows it.
    await titleBox.fill(title);
    await page.getByLabel("Category").selectOption({ label: "Lighting" });
    await expect(titleBox).toHaveValue(title);
    await expect(descriptionBox).toHaveValue(lightingText);

    await page
      .getByLabel("Department", { exact: true })
      .selectOption({ label: DEMO_DEPARTMENT });
    await page
      .getByLabel("Building", { exact: true })
      .selectOption({ label: DEMO_BUILDING });
    const floor = page.getByLabel("Floor", { exact: true });
    await expect(floor.locator("option")).not.toHaveCount(1);
    await floor.selectOption({ index: 1 });
    await page.getByRole("button", { name: "Submit issue" }).click();

    await expect(page).toHaveURL(/\/issues\/[0-9a-f-]{36}$/);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(page.getByText(lightingText)).toBeVisible();
  });

  test("reports a problem in a first-floor computer lab", async ({ page }) => {
    const title = uniqueTitle("Lab PCs offline");
    await signIn(page, "teacher");
    await page.goto("/issues/new");
    await page.getByLabel("Category").selectOption({ label: "Other" });
    await page.getByLabel("Title").fill(title);
    await page.getByLabel("Description").fill("Three computers have no power.");
    await page
      .getByLabel("Department", { exact: true })
      .selectOption({ label: DEMO_DEPARTMENT });
    await page
      .getByLabel("Building", { exact: true })
      .selectOption({ label: "CS Labs" });
    await page
      .getByLabel("Floor", { exact: true })
      .selectOption({ label: "First Floor" });
    const room = page.getByLabel("Room (optional)");
    await expect(room.locator("option")).toHaveCount(3);
    await room.selectOption({ label: "Lab 3" });
    await page.getByRole("button", { name: "Submit issue" }).click();

    await expect(page).toHaveURL(/\/issues\/[0-9a-f-]{36}$/);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(
      page.getByText("CS Labs · First Floor · Lab 3", { exact: true }),
    ).toBeVisible();
  });

  test("sees the status of their own report change", async ({ page }) => {
    const teacher = await apiAs("teacher");
    const issue = await createIssue(teacher, uniqueTitle("Broken chair"));
    const chairman = await apiAs("chairman");
    await setStatus(chairman, issue.id, "under_review");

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
