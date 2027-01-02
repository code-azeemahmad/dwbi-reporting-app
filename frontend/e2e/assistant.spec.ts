import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

// The model is a stand-in (backend/scripts/e2e_ollama.py); the data and the rest are real.

test("a chairman asks for the number of classrooms and opens it in the explorer", async ({
  page,
}) => {
  await signIn(page, "chairman");
  const panel = page.getByRole("region", { name: "Ask about your data" });
  await panel
    .getByLabel("Your question")
    .fill("What is the total number of classrooms?");
  await panel.getByRole("button", { name: "Ask", exact: true }).click();

  const answer = panel.getByText(/^There are \d+ classrooms\.$/);
  await expect(answer).toBeVisible({ timeout: 30_000 });
  await expect(panel.getByText("Room type:")).toBeVisible();
  const count = (await answer.textContent())?.match(/\d+/)?.[0] ?? "";

  await panel.getByRole("link", { name: "Open in Explorer" }).click();
  await expect(page).toHaveURL(/tab=explorer.*room_type=Classroom/);
  await expect(
    page.getByText(new RegExp(`Overall: ${count}\\b`)),
  ).toBeVisible();
  await page.getByRole("button", { name: "All room types" }).click();
  await expect(page).not.toHaveURL(/[?&]room_type=/);
});

test("an administrator compares buildings, then asks about another year", async ({
  page,
}) => {
  await signIn(page, "admin");
  const panel = page.getByRole("region", { name: "Ask about your data" });
  const question = panel.getByLabel("Your question");

  await question.fill(
    "How many issues were reported in each building in 2026?",
  );
  await question.press("Enter");
  await expect(panel.getByText("Issues by building")).toBeVisible({
    timeout: 30_000,
  });
  await expect(panel.getByText("Observatory").first()).toBeVisible();

  await question.fill("and in 2025?");
  await question.press("Enter");
  await expect(panel.getByText(/^Issues in 2025: /)).toBeVisible();
  await expect(panel.getByText("Issues by building")).toBeVisible();
});

test("a teacher is not offered the assistant", async ({ page }) => {
  await signIn(page, "teacher");
  await expect(page.getByRole("heading", { name: /^Welcome, / })).toBeVisible();
  await expect(page.getByText("Ask about your data")).toHaveCount(0);
});
