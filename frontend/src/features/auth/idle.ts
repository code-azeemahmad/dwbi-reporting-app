/**
 * Inactivity tracking shared by every tab of the browser.
 *
 * The time of the last user activity is kept in localStorage, so working in one tab keeps
 * the others signed in too. Each tab compares it with the clock once a second; timers
 * that a sleeping laptop or a background tab delays still give the right answer.
 */

export const ACTIVITY_STORAGE_KEY = "dwbi:last-activity";
/** How long before the sign-out the warning appears. */
export const IDLE_WARNING_MS = 60_000;
/** Activity is written at most this often; a sign-out minutes away needs no more. */
export const ACTIVITY_WRITE_INTERVAL_MS = 5_000;

export type IdleState =
  | { phase: "active" }
  | { phase: "warning"; secondsLeft: number }
  | { phase: "expired" };

export function idleState(
  now: number,
  lastActivity: number,
  timeoutMs: number,
  warningMs: number = Math.min(IDLE_WARNING_MS, timeoutMs / 2),
): IdleState {
  const remaining = lastActivity + timeoutMs - now;
  if (remaining <= 0) return { phase: "expired" };
  if (remaining <= warningMs)
    return { phase: "warning", secondsLeft: Math.ceil(remaining / 1000) };
  return { phase: "active" };
}

export function sameIdleState(a: IdleState, b: IdleState): boolean {
  if (a.phase !== b.phase) return false;
  return a.phase !== "warning" || a.secondsLeft === (b as typeof a).secondsLeft;
}

// Fallback for browsers that refuse localStorage (some private modes).
let lastActivityHere = 0;

function readStored(): number {
  try {
    const value = Number(window.localStorage.getItem(ACTIVITY_STORAGE_KEY));
    return Number.isFinite(value) ? value : 0;
  } catch {
    return 0;
  }
}

/** The latest activity seen in any tab. */
export function readLastActivity(): number {
  return Math.max(lastActivityHere, readStored());
}

/** Note user activity now. Throttled unless `force` (sign-in, "Stay signed in"). */
export function recordActivity(now: number = Date.now(), force = false): void {
  if (!force && now - lastActivityHere < ACTIVITY_WRITE_INTERVAL_MS) return;
  lastActivityHere = now;
  try {
    window.localStorage.setItem(ACTIVITY_STORAGE_KEY, String(now));
  } catch {
    // Storage unavailable: this tab still tracks its own activity.
  }
}

/** Test hook. */
export function resetIdleTrackingForTests(): void {
  lastActivityHere = 0;
}
