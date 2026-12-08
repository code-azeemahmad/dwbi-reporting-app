import { expect, test, type Page } from "@playwright/test";

import { signIn } from "./helpers";

async function signOutFromMenu(page: Page): Promise<void> {
  await page.getByRole("button", { name: /^Account:/ }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
}

test.describe("Session", () => {
  test("signing out leaves an empty sign-in form and no way back in", async ({
    page,
  }) => {
    await signIn(page, "teacher");
    await page.goto("/issues");
    await expect(page.getByRole("button", { name: /^Account:/ })).toBeVisible();

    await signOutFromMenu(page);

    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByLabel("Email")).toHaveValue("");
    await expect(page.getByLabel("Password", { exact: true })).toHaveValue("");
    await expect(page.locator("form").getByRole("alert")).toHaveCount(0);

    // Back lands on a signed-in page from before: it must not show it again.
    await page.goBack();
    await expect(page).toHaveURL(/\/login/);
    await expect(page.getByRole("button", { name: /^Account:/ })).toHaveCount(
      0,
    );
  });

  test("a signed-in user opening the sign-in page goes to the app", async ({
    page,
  }) => {
    await signIn(page, "teacher");

    await page.goto("/login");

    await expect(page).toHaveURL(/\/dashboard/);
  });

  test("signing out in one tab signs out the others", async ({ page }) => {
    await signIn(page, "teacher");
    const other = await page.context().newPage();
    await other.goto("/issues");
    await expect(
      other.getByRole("button", { name: /^Account:/ }),
    ).toBeVisible();

    await signOutFromMenu(page);

    await expect(other).toHaveURL(/\/login/);
    await expect(other.getByLabel("Email")).toHaveValue("");
  });

  test("an idle session warns, can be kept, then signs out", async ({
    page,
  }) => {
    await page.clock.install();
    await signIn(page, "teacher");
    await expect(page.getByRole("button", { name: /^Account:/ })).toBeVisible();

    await page.clock.fastForward("29:05");
    const warning = page.getByRole("dialog", { name: "Are you still there?" });
    await expect(warning).toBeVisible();
    await warning.getByRole("button", { name: "Stay signed in" }).click();
    await expect(warning).toBeHidden();

    await page.clock.fastForward("30:05");

    await expect(page).toHaveURL(/\/login\?reason=idle/);
    await expect(
      page.getByText("You were signed out after a period of inactivity."),
    ).toBeVisible();
    await expect(page.getByLabel("Email")).toHaveValue("");
  });
});
