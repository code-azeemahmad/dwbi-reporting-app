import { expect, test } from "@playwright/test";

import {
  NOT_FOUND_MESSAGE,
  apiAs,
  createIssue,
  demoLocation,
  signIn,
  uniqueTitle,
} from "./helpers";

test.describe("Chairman", () => {
  test("sees department analytics and filters issues by status", async ({
    page,
  }) => {
    const teacher = await apiAs("teacher");
    await createIssue(teacher, uniqueTitle("Dashboard sample"));

    await signIn(page, "chairman");
    await page.goto("/dashboard");
    for (const chart of [
      "Issues by status",
      "Issues by priority",
      "Issues by category",
      "Most affected rooms",
    ]) {
      await expect(page.getByText(chart, { exact: true })).toBeVisible();
    }

    await page.goto("/issues");
    await page.getByLabel("Status", { exact: true }).selectOption("submitted");
    await expect(
      page.getByRole("button", { name: "Remove filter: Status: Submitted" }),
    ).toBeVisible();
    await expect(page).toHaveURL(/status=submitted/);
  });
});

test.describe("System administrator", () => {
  test("adds an issue category", async ({ page }) => {
    const name = uniqueTitle("HVAC");
    await signIn(page, "admin");
    await page.goto("/admin/categories");
    await page.getByRole("button", { name: "Add category" }).click();
    await page.getByLabel("Category name").fill(name);
    await page.getByRole("button", { name: "Add", exact: true }).click();
    await expect(page.getByText(name, { exact: true })).toBeVisible();

    const teacher = await apiAs("teacher");
    const res = await teacher.get("categories");
    const names = ((await res.json()) as { name: string }[]).map((c) => c.name);
    expect(names).toContain(name);
  });

  test("adds a building to a department", async ({ page }) => {
    const name = uniqueTitle("Annex");
    await signIn(page, "admin");
    await page.goto("/admin/organization");
    await page
      // Anchored: the row's menu button is "Actions for Computer Science Department".
      .getByRole("button", { name: /^Computer Science Department/ })
      .click();
    await page.getByRole("button", { name: "Add building" }).click();
    await page.getByLabel("Building name").fill(name);
    await page.getByRole("button", { name: "Add", exact: true }).click();
    await expect(page.getByText(name, { exact: true })).toBeVisible();

    const teacher = await apiAs("teacher");
    const location = await demoLocation(teacher);
    const res = await teacher.get("buildings", {
      params: { department_id: location.department_id },
    });
    const names = ((await res.json()) as { name: string }[]).map((b) => b.name);
    expect(names).toContain(name);
  });

  test("an officer of another department cannot see this department's issues", async ({
    page,
  }) => {
    const admin = await apiAs("admin");
    const code = `E${Date.now().toString(36).toUpperCase()}`.slice(0, 10);
    const dept = await admin.post("departments", {
      data: { name: `E2E Department ${code}`, code },
    });
    expect(dept.status(), await dept.text()).toBe(201);
    const { id: departmentId } = (await dept.json()) as { id: string };

    const email = `officer-${code.toLowerCase()}@example.edu`;
    const password = `pw-${code}-long-enough`;
    const user = await admin.post("users", {
      data: {
        full_name: "Other Officer",
        email,
        password,
        roles: [{ role: "convenience_officer", department_id: departmentId }],
      },
    });
    expect(user.status(), await user.text()).toBe(201);

    const teacher = await apiAs("teacher");
    const issue = await createIssue(teacher, uniqueTitle("Isolated issue"));

    await page.goto("/login");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).not.toHaveURL(/\/login/);

    await page.goto(`/issues/${issue.id}`);
    await expect(page.getByText(NOT_FOUND_MESSAGE)).toBeVisible();
    await page.goto("/issues");
    await expect(page.getByText(issue.title)).toHaveCount(0);
  });
});
