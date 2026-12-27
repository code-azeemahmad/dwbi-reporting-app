import { expect, test, type Page } from "@playwright/test";

import {
  DEMO_BUILDING,
  DEMO_DEPARTMENT,
  apiAs,
  getJson,
  signIn,
  uniqueTitle,
} from "./helpers";

// Chromium's built-in fake camera and microphone, with the permission granted.
test.use({
  launchOptions: {
    args: [
      "--use-fake-device-for-media-stream",
      "--use-fake-ui-for-media-stream",
    ],
  },
});

const HOLD_MS = 2_500;

async function openCamera(page: Page) {
  await page.getByRole("button", { name: "Add instant photo" }).click();
  const camera = page.getByRole("dialog", { name: "Camera" });
  await expect(
    camera.getByRole("button", { name: "Take photo" }),
  ).toBeEnabled();
  return camera;
}

async function holdShutter(page: Page) {
  await page.getByRole("button", { name: "Take photo" }).hover();
  await page.mouse.down();
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toBeVisible();
  await page.waitForTimeout(HOLD_MS);
  await page.mouse.up();
}

test("a teacher adds an instant photo and video, and the chairman plays it", async ({
  page,
}) => {
  const title = uniqueTitle("Tube light flickers");
  let downloads = 0;
  page.on("download", () => (downloads += 1));
  await signIn(page, "teacher");
  await page.goto("/issues/new");
  await page.getByLabel("Category").selectOption({ label: "Lighting" });
  await page.getByLabel("Title").fill(title);
  await page
    .getByLabel("Department", { exact: true })
    .selectOption({ label: DEMO_DEPARTMENT });
  await page
    .getByLabel("Building", { exact: true })
    .selectOption({ label: DEMO_BUILDING });
  await page
    .getByLabel("Floor", { exact: true })
    .selectOption({ label: "Ground Floor" });

  const camera = await openCamera(page);
  await camera.getByRole("button", { name: "Take photo" }).click();
  await expect(camera.getByRole("status")).toHaveText("1 uploaded");
  await holdShutter(page);
  await expect(camera.getByRole("status")).toHaveText("2 uploaded");
  await camera.getByRole("button", { name: "Done" }).click();
  await expect(camera).toBeHidden();
  await expect(page.getByText("Uploaded", { exact: true })).toHaveCount(2);

  await page.getByRole("button", { name: "Submit issue" }).click();
  await expect(page).toHaveURL(/\/issues\/[0-9a-f-]{36}$/);
  const issueId = page.url().split("/").pop() as string;
  const files = await getJson<{ content_type: string; file_size: number }[]>(
    await apiAs("chairman"),
    `issues/${issueId}/images`,
  );
  expect(files.map((f) => f.content_type.split("/")[0]).sort()).toEqual([
    "image",
    "video",
  ]);
  for (const file of files) expect(file.file_size).toBeGreaterThan(1_000);
  expect(downloads).toBe(0);

  await page.context().clearCookies();
  await signIn(page, "chairman");
  await page.goto(`/issues/${issueId}`);
  await page.getByRole("button", { name: /^Play video/ }).click();
  const player = page.getByRole("dialog").locator("video");
  await expect
    .poll(() => player.evaluate((v: HTMLVideoElement) => v.currentTime))
    .toBeGreaterThan(0.5);
  expect(
    await player.evaluate((v: HTMLVideoElement) => v.videoWidth),
  ).toBeGreaterThan(0);
});

test("closing the camera keeps the form and turns the camera off", async ({
  page,
}) => {
  await signIn(page, "teacher");
  await page.goto("/issues/new");
  await page.getByLabel("Title").fill("Half-written report");
  const camera = await openCamera(page);
  const live = () =>
    page.evaluate(() =>
      ((window as { __tracks?: MediaStreamTrack[] }).__tracks ?? []).some(
        (t) => t.readyState === "live",
      ),
    );
  await page.evaluate(() => {
    const video = document.querySelector<HTMLVideoElement>(
      'video[aria-label="Camera view"]',
    );
    (window as { __tracks?: MediaStreamTrack[] }).__tracks = (
      video?.srcObject as MediaStream
    ).getTracks();
  });
  expect(await live()).toBe(true);

  await camera.getByRole("button", { name: "Close camera" }).click();

  await expect(camera).toBeHidden();
  expect(await live()).toBe(false);
  await expect(page.getByLabel("Title")).toHaveValue("Half-written report");
});

test("the camera screen fits a small phone", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 });
  await signIn(page, "teacher");
  await page.goto("/issues/new");
  const camera = await openCamera(page);

  for (const name of ["Close camera", "Switch camera", "Take photo", "Done"])
    await expect(
      camera.getByRole("button", { name, exact: true }),
    ).toBeInViewport({ ratio: 1 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
  await page.screenshot({ path: test.info().outputPath("camera-320.png") });
});
