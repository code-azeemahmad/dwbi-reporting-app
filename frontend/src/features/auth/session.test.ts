import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api-client";

const apiPost = vi.fn();
const hardNavigate = vi.fn();
const reloadPage = vi.fn();
let path = "/issues?status=open";

vi.mock("@/lib/api-client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api-client")>()),
  api: { post: (...args: unknown[]) => apiPost(...args) },
}));
vi.mock("@/lib/navigation", () => ({
  hardNavigate: (url: string) => hardNavigate(url),
  reloadPage: () => reloadPage(),
  currentPath: () => path,
}));

const session = await import("./session");

function setPathname(pathname: string) {
  window.history.replaceState(null, "", pathname);
}

beforeEach(() => {
  session.resetSignOutStateForTests();
  apiPost.mockReset().mockResolvedValue(undefined);
  hardNavigate.mockReset();
  reloadPage.mockReset();
  path = "/issues?status=open";
  setPathname("/issues");
});
afterEach(() => vi.restoreAllMocks());

describe("loginUrl", () => {
  it("is plain /login by default", () => {
    expect(session.loginUrl()).toBe("/login");
  });

  it("carries the reason and the page to return to", () => {
    expect(session.loginUrl({ reason: "idle", next: "/issues?x=1" })).toBe(
      "/login?reason=idle&next=%2Fissues%3Fx%3D1",
    );
  });

  it("never sends the user back to a sign-in page", () => {
    expect(session.loginUrl({ next: "/login?next=/x" })).toBe("/login");
  });
});

describe("parseSignOutReason", () => {
  it.each([
    ["idle", "idle"],
    ["expired", "expired"],
    ["<script>", undefined],
    [null, undefined],
  ])("%s -> %s", (raw, expected) => {
    expect(session.parseSignOutReason(raw)).toBe(expected);
  });
});

describe("signOut", () => {
  it("ends the session on the server, tells other tabs, and reloads /login", async () => {
    const post = vi.spyOn(BroadcastChannel.prototype, "postMessage");

    await session.signOut();

    expect(apiPost).toHaveBeenCalledWith("/auth/logout");
    expect(post).toHaveBeenCalledWith({ type: "logout" });
    expect(hardNavigate).toHaveBeenCalledWith("/login");
  });

  it("still reaches the sign-in page when the server call fails", async () => {
    apiPost.mockRejectedValue(new Error("offline"));

    await session.signOut({ reason: "idle" });

    expect(hardNavigate).toHaveBeenCalledWith("/login?reason=idle");
  });

  it("runs only once when several callers race", async () => {
    await Promise.all([session.signOut(), session.signOut()]);

    expect(apiPost).toHaveBeenCalledTimes(1);
    expect(hardNavigate).toHaveBeenCalledTimes(1);
  });
});

describe("handleSessionLoss", () => {
  const unauthorized = new ApiError(
    401,
    "unauthorized",
    "Authentication required",
  );

  it("signs out with 'expired' and returns here after sign-in", async () => {
    session.handleSessionLoss(unauthorized, () => true);
    await vi.waitFor(() => expect(hardNavigate).toHaveBeenCalled());

    expect(hardNavigate).toHaveBeenCalledWith(
      "/login?reason=expired&next=%2Fissues%3Fstatus%3Dopen",
    );
  });

  it("shows no 'expired' notice to someone who was never signed in", async () => {
    session.handleSessionLoss(unauthorized, () => false);
    await vi.waitFor(() => expect(hardNavigate).toHaveBeenCalled());

    expect(hardNavigate).toHaveBeenCalledWith(
      "/login?next=%2Fissues%3Fstatus%3Dopen",
    );
  });

  it("ignores other errors", () => {
    session.handleSessionLoss(new ApiError(403, "forbidden", "No"), () => true);
    session.handleSessionLoss(new Error("network"), () => true);

    expect(apiPost).not.toHaveBeenCalled();
  });

  it("ignores 401s on the sign-in pages, where they are expected", () => {
    setPathname("/login");

    session.handleSessionLoss(unauthorized, () => true);

    expect(apiPost).not.toHaveBeenCalled();
  });
});

describe("handleAuthEventFromOtherTab", () => {
  it("sends a signed-in page to /login when another tab signs out", () => {
    session.handleAuthEventFromOtherTab("logout");

    expect(hardNavigate).toHaveBeenCalledWith("/login");
  });

  it("leaves the sign-in page alone when another tab signs out", () => {
    setPathname("/login");

    session.handleAuthEventFromOtherTab("logout");

    expect(hardNavigate).not.toHaveBeenCalled();
  });

  it("moves a sign-in page into the app when another tab signs in", () => {
    setPathname("/signup");

    session.handleAuthEventFromOtherTab("login");

    expect(hardNavigate).toHaveBeenCalledWith("/dashboard");
  });

  it("reloads an app page when another tab signs in, to show the right user", () => {
    session.handleAuthEventFromOtherTab("login");

    expect(reloadPage).toHaveBeenCalled();
  });
});

describe("reloadPagesRestoredFromCache", () => {
  function pageShow(persisted: boolean): Event {
    const event = new Event("pageshow");
    Object.defineProperty(event, "persisted", { value: persisted });
    return event;
  }

  it("reloads a page the back/forward cache restored", () => {
    const stop = session.reloadPagesRestoredFromCache();

    window.dispatchEvent(pageShow(false));
    expect(reloadPage).not.toHaveBeenCalled();
    window.dispatchEvent(pageShow(true));
    expect(reloadPage).toHaveBeenCalledTimes(1);

    stop();
    window.dispatchEvent(pageShow(true));
    expect(reloadPage).toHaveBeenCalledTimes(1);
  });
});
