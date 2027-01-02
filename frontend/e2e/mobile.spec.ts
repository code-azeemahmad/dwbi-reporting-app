import { expect, test, type Page } from "@playwright/test";

import {
  apiAs,
  createIssue,
  sentToMaintenance,
  setStatus,
  signIn,
  startJob,
  uniqueTitle,
  type Persona,
} from "./helpers";

/**
 * Touch audit: a phone held upright and sideways, and a tablet. responsive.spec.ts
 * checks that pages fit; this checks that they can be used with a finger.
 */

const PHONE = { width: 360, height: 740 };
const PHONE_SIDEWAYS = { width: 740, height: 360 };
const TABLET = { width: 820, height: 1180 };

// iPhones zoom into a field with smaller text and stay zoomed in.
const MIN_FIELD_TEXT_PX = 16;
const MIN_TARGET_PX = 40;
const MAX_ACTION_BAR_PX = 80;

test.use({ viewport: PHONE, hasTouch: true, isMobile: true });

let issueId = "";
let jobId = "";

const PAGES: Record<"public" | Exclude<Persona, "teacher2">, () => string[]> = {
  public: () => ["/login", "/signup", "/forgot-password"],
  teacher: () => ["/issues/new", "/reports", "/notifications", "/account"],
  chairman: () => ["/dashboard", "/issues", `/issues/${issueId}`],
  maintenance: () => ["/dashboard", "/issues", `/issues/${jobId}`],
  admin: () => [
    "/admin/users",
    "/admin/organization",
    "/admin/categories",
    "/analytics",
    "/analytics?tab=costs",
    "/analytics?tab=explorer&rows=building&columns=category",
    "/analytics?tab=explorer&rows=category&columns=season&view=table",
  ],
};

/** Fields with small text, and controls too short for a finger, in words. */
async function touchProblems(page: Page): Promise<string[]> {
  return page.evaluate(
    ({ minText, minTarget }) => {
      const problems: string[] = [];
      const visible = (el: Element) => {
        const r = el.getBoundingClientRect();
        return r.width > 1 && r.height > 1;
      };
      const name = (el: Element) =>
        `<${el.tagName.toLowerCase()}> "${(el.getAttribute("aria-label") ?? el.textContent ?? el.id).trim().slice(0, 40)}"`;
      const all = (selector: string) =>
        Array.from(document.querySelectorAll(selector)).filter(visible);

      const fields =
        "input:not([type=checkbox], [type=radio], [type=file]), select, textarea";
      for (const el of all(fields)) {
        const size = parseFloat(getComputedStyle(el).fontSize);
        if (size < minText) problems.push(`${name(el)} text ${size}px`);
      }
      // A link in running text is exempt, as in WCAG 2.5.8; the others are not.
      const controls = `button, [role=button], summary, select, nav a, a[data-slot=button], a[data-tap], label:has(input), ${fields}`;
      for (const el of all(controls)) {
        // Invisible padding around small links counts: it takes the tap.
        const around = parseFloat(getComputedStyle(el, "::after").height) || 0;
        const height = Math.max(el.getBoundingClientRect().height, around);
        if (height < minTarget - 0.5)
          problems.push(`${name(el)} ${Math.round(height)}px high`);
      }
      return problems;
    },
    { minText: MIN_FIELD_TEXT_PX, minTarget: MIN_TARGET_PX },
  );
}

test.beforeAll(async () => {
  const issue = await createIssue(
    await apiAs("teacher"),
    uniqueTitle("Touch audit: loose handle on the classroom door"),
  );
  issueId = issue.id;
  await setStatus(await apiAs("chairman"), issueId, "under_review");
  jobId = (
    await sentToMaintenance("Touch audit: broken door closer in the corridor")
  ).id;
  await startJob(jobId);
});

for (const audience of Object.keys(PAGES) as (keyof typeof PAGES)[]) {
  for (const [device, size] of Object.entries({
    phone: PHONE,
    tablet: TABLET,
  })) {
    test(`${audience} pages can be used with a finger on a ${device}`, async ({
      page,
    }) => {
      test.setTimeout(60_000 + PAGES[audience]().length * 20_000);
      await page.setViewportSize(size);
      if (audience !== "public") await signIn(page, audience);
      const problems: string[] = [];
      for (const path of PAGES[audience]()) {
        await page.goto(path);
        await page.waitForLoadState("networkidle");
        await expect(page.locator("h1").first()).toBeVisible();
        for (const problem of await touchProblems(page))
          problems.push(`${path}: ${problem}`);
      }
      expect(problems, problems.join("\n")).toEqual([]);
    });
  }
}

test("the report form keeps its buttons in one low bar", async ({ page }) => {
  await signIn(page, "teacher");
  await page.goto("/issues/new");
  const submit = page.getByRole("button", { name: "Submit issue" });
  await expect(submit).toBeInViewport();
  const bar = await submit.locator("..").boundingBox();
  expect(bar?.height).toBeLessThanOrEqual(MAX_ACTION_BAR_PX);
});

test("analytics tabs stay in one row that follows the open tab", async ({
  page,
}) => {
  await signIn(page, "admin");
  await page.goto("/analytics?tab=pipeline");
  const tabs = page.getByRole("tablist");
  await expect(page.getByRole("tab", { selected: true })).toBeInViewport({
    ratio: 0.99,
  });
  expect((await tabs.boundingBox())?.height).toBeLessThan(60);
});

test("a wide table shows where it continues and keeps its first column in place", async ({
  page,
}) => {
  await signIn(page, "admin");
  await page.goto("/analytics?tab=explorer&rows=building&columns=category");
  const table = page.getByRole("region", { name: /scrollable table/ });
  const more = table.locator("..").getByTestId("more-right");
  await expect(more).toBeVisible();
  await table.evaluate((el) => el.scrollTo({ left: el.scrollWidth }));
  await expect(more).toBeHidden();
  const firstName = table.getByRole("rowheader").first();
  // Down the page only; sideways the name must be in view by itself.
  await page.mouse.wheel(0, (await firstName.boundingBox())!.y - 200);
  await expect(firstName).toBeInViewport({ ratio: 0.99 });
});

test("picking a department brings its buildings into view", async ({
  page,
}) => {
  await signIn(page, "admin");
  await page.goto("/admin/organization");
  const heading = page.getByRole("heading", { name: /^Buildings/ });
  await expect(heading).toBeVisible();
  await page
    .getByRole("region", { name: /^Departments/ })
    .locator("button[aria-pressed]")
    .first()
    .tap();
  await expect(heading).toBeInViewport();
});

test("a dialog can be read, finished and closed on a phone held sideways", async ({
  page,
}) => {
  await page.setViewportSize(PHONE_SIDEWAYS);
  await signIn(page, "admin");
  await page.goto("/admin/users");
  await page.getByRole("button", { name: "New user" }).tap();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("heading")).toBeInViewport();
  expect(await touchProblems(page)).toEqual([]);
  const create = dialog.getByRole("button", { name: "Create user" });
  await create.scrollIntoViewIfNeeded();
  await expect(create).toBeInViewport();
  await dialog.getByRole("button", { name: "Close" }).tap();
  await expect(dialog).toBeHidden();
});
