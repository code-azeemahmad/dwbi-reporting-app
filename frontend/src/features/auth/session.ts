/**
 * Browser-side session lifecycle: signing out, and keeping every open tab in step.
 *
 * Sign-out always ends with a full page load of /login. Next.js (cacheComponents) keeps
 * recently visited pages alive but hidden, so a client-side redirect would leave the
 * previous user's pages, form values and cached data in memory.
 */
import { api, ApiError } from "@/lib/api-client";
import { currentPath, hardNavigate, reloadPage } from "@/lib/navigation";

/** Why the user lands on the sign-in page; shown as a notice there. */
export type SignOutReason = "expired" | "idle";

export const SIGN_OUT_REASONS: Record<SignOutReason, string> = {
  expired: "Your session has ended. Please sign in again.",
  idle: "You were signed out after a period of inactivity.",
};

/** Pages for signed-out visitors. */
export const AUTH_PATHS = ["/login", "/signup", "/forgot-password"] as const;

export function isAuthPath(pathname: string): boolean {
  return AUTH_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

export function parseSignOutReason(
  value: string | null,
): SignOutReason | undefined {
  return value === "expired" || value === "idle" ? value : undefined;
}

export function loginUrl(
  options: { reason?: SignOutReason; next?: string } = {},
): string {
  const params = new URLSearchParams();
  if (options.reason) params.set("reason", options.reason);
  const nextPath = options.next?.split(/[?#]/)[0];
  if (options.next && nextPath && nextPath !== "/" && !isAuthPath(nextPath))
    params.set("next", options.next);
  const query = params.toString();
  return query ? `/login?${query}` : "/login";
}

// --- Cross-tab events ------------------------------------------------------------------

type AuthEventType = "login" | "logout";
type AuthEvent = { type: AuthEventType };

const CHANNEL_NAME = "dwbi-auth";
let channel: BroadcastChannel | null | undefined;

function authChannel(): BroadcastChannel | null {
  if (channel === undefined) {
    channel =
      typeof BroadcastChannel === "undefined"
        ? null
        : new BroadcastChannel(CHANNEL_NAME);
  }
  return channel;
}

/** Tell the other open tabs that this browser signed in or out. */
export function broadcastAuthEvent(type: AuthEventType): void {
  authChannel()?.postMessage({ type } satisfies AuthEvent);
}

/** React to sign-in/out in other tabs. Returns an unsubscribe function. */
export function subscribeToAuthEvents(
  handler: (type: AuthEventType) => void,
): () => void {
  const target = authChannel();
  if (!target) return () => {};
  const listener = (event: MessageEvent<unknown>) => {
    const data = event.data as Partial<AuthEvent> | null;
    if (data?.type === "login" || data?.type === "logout") handler(data.type);
  };
  target.addEventListener("message", listener);
  return () => target.removeEventListener("message", listener);
}

/** What this tab does when another tab signs in or out. */
export function handleAuthEventFromOtherTab(type: AuthEventType): void {
  const { pathname } = window.location;
  if (type === "logout") {
    if (!isAuthPath(pathname)) hardNavigate(loginUrl());
    return;
  }
  // Signed in elsewhere: leave the sign-in pages, or reload as the (possibly new) user.
  if (isAuthPath(pathname)) hardNavigate("/dashboard");
  else reloadPage();
}

/**
 * The browser's back/forward cache can restore a whole earlier page — a signed-in
 * dashboard, or a sign-in form with typed values — after a full-page sign-out. Load such
 * a page afresh instead, so the session is checked again. Returns an unsubscribe function.
 */
export function reloadPagesRestoredFromCache(): () => void {
  const onPageShow = (event: PageTransitionEvent) => {
    if (event.persisted) reloadPage();
  };
  window.addEventListener("pageshow", onPageShow);
  return () => window.removeEventListener("pageshow", onPageShow);
}

// --- Sign-out --------------------------------------------------------------------------

let signingOut = false;

/**
 * End the session on the server (best effort), tell the other tabs, and load /login
 * from scratch. Safe to call repeatedly: only the first call does anything.
 */
export async function signOut(
  options: { reason?: SignOutReason; returnHere?: boolean } = {},
): Promise<void> {
  if (signingOut) return;
  signingOut = true;
  const next = options.returnHere ? currentPath() : undefined;
  try {
    await api.post<void>("/auth/logout");
  } catch {
    // The session may already be gone (expired, revoked); the redirect still happens
    // and the server-side session expires on its own.
  }
  broadcastAuthEvent("logout");
  hardNavigate(loginUrl({ reason: options.reason, next }));
}

/**
 * A 401 that survives the API client's one refresh-and-retry means the session is gone
 * (expired, revoked elsewhere, or the account was deactivated): sign out, and return to
 * this page after signing in. Sign-in pages expect 401s and are left alone.
 */
export function handleSessionLoss(
  error: unknown,
  wasSignedIn: () => boolean,
): void {
  if (!(error instanceof ApiError) || error.status !== 401) return;
  if (isAuthPath(window.location.pathname)) return;
  void signOut({
    reason: wasSignedIn() ? "expired" : undefined,
    returnHere: true,
  });
}

/** Test hook: forget that a sign-out already started. */
export function resetSignOutStateForTests(): void {
  signingOut = false;
}
