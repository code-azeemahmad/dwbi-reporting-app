import { expect, test } from "@playwright/test";

const PHONE = { width: 320, height: 700 };

test.describe("Signup department search", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/signup");
  });

  test("finds a department by typing part of its name", async ({ page }) => {
    await page.getByLabel("University email").fill("someone@uet.edu.pk");
    const department = page.getByRole("combobox", { name: "Department" });
    await expect(department).toBeEnabled();
    await department.click();
    const options = page.getByRole("option");
    await expect(options).toHaveCount(15);

    const search = page.getByPlaceholder("Search departments");
    await search.fill("kics");
    await expect(options).toHaveText([/KICS/]);
    await search.fill("maths");
    await expect(options).toHaveText([/Maths/]);
    await search.fill("civil");
    await expect(options).toHaveText(["Civil Engineering Department"]);
    await search.press("Enter");

    await expect(options).toHaveCount(0);
    await expect(department).toHaveText("Civil Engineering Department");
  });

  test("offers no department to a student email", async ({ page }) => {
    const lookup = page.waitForResponse((r) =>
      r.url().includes("/auth/signup/departments"),
    );
    await page
      .getByLabel("University email")
      .fill("someone@student.uet.edu.pk");

    expect(await (await lookup).json()).toEqual([]);
    await expect(
      page.getByRole("combobox", { name: "Department" }),
    ).toBeDisabled();
  });

  test("the open list fits a small phone", async ({ page }) => {
    await page.setViewportSize(PHONE);
    await page.getByLabel("University email").fill("someone@uet.edu.pk");
    await page.getByRole("combobox", { name: "Department" }).click();
    const list = page.getByRole("listbox");
    await expect(list).toBeVisible();

    const box = await list.boundingBox();
    expect(box).not.toBeNull();
    expect(box!.x).toBeGreaterThanOrEqual(0);
    expect(box!.x + box!.width).toBeLessThanOrEqual(PHONE.width);
    const pageWidth = await page.evaluate(
      () => document.documentElement.scrollWidth,
    );
    expect(pageWidth).toBeLessThanOrEqual(PHONE.width);
  });
});
