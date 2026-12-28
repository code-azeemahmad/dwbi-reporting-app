/** Public runtime configuration. Only NEXT_PUBLIC_* values are available in the browser. */
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export const API_V1 = `${API_BASE_URL}/api/v1`;

const DEFAULT_UPLOAD_MAX_MB = 10;

export function uploadMaxMb(raw: string | undefined): number {
  const megabytes = Number(raw);
  return Number.isInteger(megabytes) && megabytes > 0
    ? megabytes
    : DEFAULT_UPLOAD_MAX_MB;
}

/** Largest file the API accepts, in MB. Must match UPLOAD_MAX_BYTES on the backend. */
export const UPLOAD_MAX_MB = uploadMaxMb(process.env.NEXT_PUBLIC_UPLOAD_MAX_MB);
export const UPLOAD_MAX_BYTES = UPLOAD_MAX_MB * 1024 * 1024;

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
