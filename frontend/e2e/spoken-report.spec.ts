import { expect, test, type Page } from "@playwright/test";

import { signIn, uniqueTitle } from "./helpers";

// The speech recogniser and the model are stand-ins (the model writes nothing usable, so the
// teacher's own words are used); places, categories and the saved issue are real.

async function fakeSpeech(page: Page, heard: string): Promise<void> {
  await page.addInitScript((text) => {
    class FakeRecognition {
      lang = "";
      onresult: ((event: unknown) => void) | null = null;
      onend: (() => void) | null = null;
      start() {
        setTimeout(() => {
          const result = { isFinal: true, 0: { transcript: text } };
          this.onresult?.({ resultIndex: 0, results: [result] });
        }, 100);
      }
      stop() {
        this.onend?.();
      }
      abort() {}
    }
    Object.assign(window, {
      SpeechRecognition: FakeRecognition,
      webkitSpeechRecognition: FakeRecognition,
    });
  }, heard);
}

test("a teacher speaks a report, settles the place and submits it", async ({
  page,
}) => {
  await fakeSpeech(
    page,
    "Report this issue: location is N4, building is CS Labs, two chairs are broken",
  );
  await signIn(page, "teacher");
  await page.goto("/issues/new");

  const card = page.getByRole("region", { name: "Describe the problem" });
  await card.getByRole("button", { name: "Speak the problem" }).click();
  await expect(card.getByLabel("The problem in your own words")).toHaveValue(
    /two chairs are broken$/,
  );
  await card.getByRole("button", { name: "Stop speaking the problem" }).click();
  await card.getByRole("button", { name: "Fill in the form" }).click();

  // N4 is not in CS Labs: the teacher decides.
  await expect(
    card.getByText(/N4 is in CS Lecture Theatres, not in CS Labs/),
  ).toBeVisible({ timeout: 30_000 });
  await expect(page.getByLabel("Building")).toHaveValue("");
  await card.getByRole("button", { name: /· N4$/ }).click();
  const chosen = (label: string) =>
    page.getByLabel(label).locator("option:checked");
  await expect(chosen("Room (optional)")).toHaveText(/^N4/);
  await expect(chosen("Floor")).toHaveText("Ground Floor");
  await expect(chosen("Category")).toHaveText("Furniture");
  await expect(page.getByText("From your report").first()).toBeVisible();

  const title = uniqueTitle("Two broken chairs");
  await page.getByLabel("Title").fill(title);
  await page.getByRole("button", { name: "Submit issue" }).click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await expect(page.getByText(/two chairs are broken/).first()).toBeVisible();
});
