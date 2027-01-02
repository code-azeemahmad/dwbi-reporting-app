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
 * Layout audit: every page, for every role, at phone through large-desktop widths.
 * A page must never scroll sideways, and no element may stick out past the viewport
 * unless it sits inside its own scrolling container (e.g. a wide table). Full-page
 * screenshots are kept in the test output for visual review.
 */

const WIDTHS = [320, 375, 768, 1024, 1440, 1920] as const;
const HEIGHT = 900;

let issueId = "";
let jobId = "";

type Audience = Exclude<Persona, "teacher2"> | "public";

const PAGES: Record<Audience, () => string[]> = {
  public: () => ["/login", "/signup", "/forgot-password"],
  teacher: () => [
    "/dashboard",
    "/issues/new",
    "/reports",
    `/issues/${issueId}`,
    "/notifications",
    "/account",
  ],
  chairman: () => [
    "/dashboard",
    "/issues",
    `/issues/${issueId}`,
    "/analytics",
    "/analytics?tab=classrooms",
    "/analytics?tab=problems",
    "/analytics?tab=monthly",
  ],
  maintenance: () => ["/dashboard", "/issues", `/issues/${jobId}`],
  admin: () => [
    "/dashboard",
    "/admin/users",
    "/admin/organization",
    "/admin/categories",
    "/analytics?tab=departments",
    "/analytics?tab=performance",
    "/analytics?tab=costs",
    "/analytics?tab=pipeline",
    "/analytics?tab=explorer&rows=building&columns=category",
    "/analytics?tab=explorer&rows=room&columns=month&view=table",
  ],
};

// The limit grows with the list of pages, so adding a page cannot use it up.
const SIGN_IN_MS = 60_000;
const PER_PAGE_MS = 20_000;

interface Overflow {
  pageScrollsSideways: boolean;
  offenders: string[];
}

/** Elements that extend past the viewport, ignoring ones clipped by a scroller. */
async function findOverflow(page: Page): Promise<Overflow> {
  return page.evaluate(() => {
    const vw = document.documentElement.clientWidth;
    const SLACK = 1;
    const clipsX = (el: Element) =>
      ["auto", "scroll", "hidden", "clip"].includes(
        getComputedStyle(el).overflowX,
      );
    const describe = (el: Element) => {
      const cls = (el.getAttribute("class") ?? "").split(/\s+/).slice(0, 6);
      const text = (el.textContent ?? "").trim().slice(0, 40);
      const r = el.getBoundingClientRect();
      return `<${el.tagName.toLowerCase()} class="${cls.join(" ")}"> "${text}" [${Math.round(r.left)}..${Math.round(r.right)} of ${vw}]`;
    };
    const offenders: string[] = [];
    for (const el of Array.from(document.body.querySelectorAll("*"))) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if (r.right <= vw + SLACK && r.left >= -SLACK) continue;
      // Visually hidden helpers (sr-only, skip links) are clipped to nothing.
      const style = getComputedStyle(el);
      if (style.clip === "rect(0px, 0px, 0px, 0px)" || r.width <= 1) continue;
      let clipped = false;
      for (
        let p = el.parentElement;
        p && p !== document.body;
        p = p.parentElement
      ) {
        if (!clipsX(p)) continue;
        const pr = p.getBoundingClientRect();
        if (pr.right <= vw + SLACK && pr.left >= -SLACK) {
          clipped = true;
          break;
        }
      }
      if (!clipped) offenders.push(describe(el));
    }
    return {
      pageScrollsSideways:
        document.documentElement.scrollWidth > vw + SLACK ||
        document.body.scrollWidth > vw + SLACK,
      offenders: offenders.slice(0, 15),
    };
  });
}

test.beforeAll(async () => {
  const teacher = await apiAs("teacher");
  const issue = await createIssue(
    teacher,
    uniqueTitle("Responsive audit: water dripping from the ceiling tiles"),
  );
  issueId = issue.id;
  const chairman = await apiAs("chairman");
  await setStatus(chairman, issueId, "under_review");
  jobId = (
    await sentToMaintenance(
      "Responsive audit: broken door closer in the corridor",
    )
  ).id;
  await startJob(jobId);
});

for (const width of WIDTHS) {
  for (const audience of Object.keys(PAGES) as Audience[]) {
    test(`${audience} pages fit at ${width}px`, async ({ page }, testInfo) => {
      test.setTimeout(SIGN_IN_MS + PAGES[audience]().length * PER_PAGE_MS);
      await page.setViewportSize({ width, height: HEIGHT });
      if (audience !== "public") await signIn(page, audience);
      const problems: string[] = [];
      for (const path of PAGES[audience]()) {
        await page.goto(path);
        await page.waitForLoadState("networkidle");
        await expect(page.locator("h1").first()).toBeVisible();
        const slug = path.replace(/[0-9a-f-]{36}/, "id").replace(/[/?=]/g, "_");
        await page.screenshot({
          path: testInfo.outputPath(`${width}${slug}.png`),
          fullPage: true,
        });
        const result = await findOverflow(page);
        if (result.pageScrollsSideways || result.offenders.length > 0) {
          const scroll = result.pageScrollsSideways
            ? " (page scrolls sideways)"
            : "";
          problems.push(
            `${path} @ ${width}px${scroll}\n    ${result.offenders.join("\n    ")}`,
          );
        }
      }
      expect(problems, problems.join("\n")).toEqual([]);
    });
  }
}
