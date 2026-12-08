/** Public runtime configuration. Only NEXT_PUBLIC_* values are available in the browser. */
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export const API_V1 = `${API_BASE_URL}/api/v1`;

const DEFAULT_IDLE_TIMEOUT_MINUTES = 30;

function idleTimeoutMinutes(raw: string | undefined): number {
  const minutes = Number(raw);
  return Number.isFinite(minutes) && minutes > 0
    ? minutes
    : DEFAULT_IDLE_TIMEOUT_MINUTES;
}

/** Sign out after this long without activity in any tab (shared computers). */
export const IDLE_TIMEOUT_MS =
  idleTimeoutMinutes(process.env.NEXT_PUBLIC_IDLE_TIMEOUT_MINUTES) * 60_000;
