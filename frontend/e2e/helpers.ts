import {
  expect,
  request,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

/** Values provided by scripts/e2e.sh (validated in playwright.config.ts). */
const API_URL = process.env.E2E_API_URL as string;
const WEB_URL = process.env.E2E_BASE_URL as string;
const PASSWORD = process.env.E2E_PASSWORD as string;

/** Accounts created by `python -m app.cli seed --demo` on the isolated E2E database. */
export const USERS = {
  teacher: "teacher@example.edu",
  teacher2: "teacher2@example.edu",
  officer: "officer@example.edu",
  chairman: "chairman@example.edu",
  maintenance: "maintenance@example.edu",
  admin: "admin@example.edu",
} as const;
export type Persona = keyof typeof USERS;

/** A valid 1×1 PNG, small enough to keep uploads fast. */
export const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "base64",
);

export const DEMO_DEPARTMENT = "Computer Science Department";
export const DEMO_BUILDING = "CSE Building";

export const NOT_FOUND_MESSAGE =
  "This issue does not exist or you do not have access to it.";

/** Unique suffix so journeys never collide with each other or with reruns. */
export function uniqueTitle(prefix: string): string {
  return `${prefix} ${Date.now().toString(36)}`;
}

export async function signIn(page: Page, persona: Persona): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Email").fill(USERS[persona]);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  // Generous: the first sign-in on a cold, memory-constrained stack can be slow.
  await expect(page).not.toHaveURL(/\/login/, { timeout: 30_000 });
}

/**
 * Authenticated API client for setup and server-side assertions. Sends the web
 * origin so the backend's CSRF origin check treats it like the browser app.
 */
export async function apiAs(persona: Persona): Promise<APIRequestContext> {
  const ctx = await request.newContext({
    baseURL: `${API_URL}/api/v1/`,
    extraHTTPHeaders: { Origin: WEB_URL },
  });
  const res = await ctx.post("auth/login", {
    data: { email: USERS[persona], password: PASSWORD },
  });
  expect(res.status(), `API login as ${persona}`).toBe(200);
  return ctx;
}

export async function getJson<T>(
  ctx: APIRequestContext,
  path: string,
  params?: Record<string, string>,
): Promise<T> {
  const res = await ctx.get(path, { params });
  expect(res.ok(), `GET ${path} -> ${res.status()}`).toBeTruthy();
  return (await res.json()) as T;
}

interface Entity {
  id: string;
  name: string;
}
interface RoleGrant {
  role: string;
  department_id: string | null;
}
export interface CreatedIssue {
  id: string;
  issue_number: string;
  title: string;
}
export interface DemoLocation {
  department_id: string;
  building_id: string;
  floor_id: string;
  room_id: string;
  category_id: string;
}

/** The teacher's department and the first building/floor/room of the demo seed. */
export async function demoLocation(
  reporter: APIRequestContext,
): Promise<DemoLocation> {
  const me = await getJson<{ roles: RoleGrant[] }>(reporter, "auth/me");
  const department_id = me.roles.find((r) => r.role === "teacher")
    ?.department_id as string;
  const buildings = await getJson<Entity[]>(reporter, "buildings", {
    department_id,
  });
  // Pin the seeded building: other journeys add buildings without floors.
  const building = buildings.find((b) => b.name === DEMO_BUILDING) as Entity;
  const [floor] = await getJson<Entity[]>(reporter, "floors", {
    building_id: building.id,
  });
  const [room] = await getJson<Entity[]>(reporter, "rooms", {
    floor_id: floor.id,
  });
  const categories = await getJson<Entity[]>(reporter, "categories");
  const category = categories.find((c) => c.name === "Lighting") as Entity;
  return {
    department_id,
    building_id: building.id,
    floor_id: floor.id,
    room_id: room.id,
    category_id: category.id,
  };
}

/** Create an issue through the API as setup for a journey. */
export async function createIssue(
  reporter: APIRequestContext,
  title: string,
): Promise<CreatedIssue> {
  const location = await demoLocation(reporter);
  const res = await reporter.post("issues", {
    data: {
      ...location,
      title,
      description: "Created by the E2E suite as setup for a journey.",
      priority: "medium",
      upload_ids: [],
    },
  });
  expect(res.status(), `create issue: ${await res.text()}`).toBe(201);
  return (await res.json()) as CreatedIssue;
}

export async function setStatus(
  ctx: APIRequestContext,
  issueId: string,
  status: string,
  reason?: string,
): Promise<void> {
  const res = await ctx.patch(`issues/${issueId}/status`, {
    data: reason ? { status, reason } : { status },
  });
  expect(res.status(), `status -> ${status}: ${await res.text()}`).toBe(200);
}

export async function issueStatus(
  ctx: APIRequestContext,
  issueId: string,
): Promise<string> {
  const issue = await getJson<{ status: string }>(ctx, `issues/${issueId}`);
  return issue.status;
}
