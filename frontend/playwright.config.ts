import { defineConfig, devices } from "@playwright/test";

/**
 * Browser E2E for the critical journeys in docs/testing/testing.md.
 * Run through `scripts/e2e.sh`, which starts an isolated local stack (never Supabase)
 * and passes E2E_BASE_URL, E2E_API_URL and E2E_PASSWORD.
 */
const baseURL = process.env.E2E_BASE_URL;
if (!baseURL || !process.env.E2E_API_URL || !process.env.E2E_PASSWORD) {
  throw new Error(
    "E2E_BASE_URL, E2E_API_URL and E2E_PASSWORD are required; run scripts/e2e.sh",
  );
}

export default defineConfig({
  testDir: "./e2e",
  // Journeys share one seeded database; run them one at a time for determinism.
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
