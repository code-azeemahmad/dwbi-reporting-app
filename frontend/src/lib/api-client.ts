import { API_BASE_URL, API_V1 } from "@/lib/config";

/** Error envelope returned by the backend: { error: { code, message, details } }. */
export interface ApiErrorBody {
  error?: { code?: string; message?: string; details?: unknown };
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(
    status: number,
    code: string,
    message: string,
    details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export type QueryValue = string | number | boolean | null | undefined;

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  query?: Record<string, QueryValue | QueryValue[]>;
  signal?: AbortSignal;
  /** Internal: skip the automatic refresh-and-retry on 401. */
  skipAuthRefresh?: boolean;
}

const ASSET_PROTOCOLS = new Set(["http:", "https:"]);

/**
 * Turn a signed object URL from the API into an <img> src.
 * Local storage returns a path on the API ("/api/v1/files/..."); Supabase Storage
 * returns an absolute https URL. Anything that is not http(s) is refused.
 */
export function resolveAssetUrl(url: string): string | undefined {
  if (url.startsWith("/") && !url.startsWith("//"))
    return `${API_BASE_URL}${url}`;
  try {
    const parsed = new URL(url);
    return ASSET_PROTOCOLS.has(parsed.protocol) ? parsed.toString() : undefined;
  } catch {
    return undefined;
  }
}

export function buildUrl(
  path: string,
  query?: RequestOptions["query"],
): string {
  const url = new URL(`${API_V1}${path.startsWith("/") ? path : `/${path}`}`);
  if (query) {
    for (const [key, raw] of Object.entries(query)) {
      const values = Array.isArray(raw) ? raw : [raw];
      for (const value of values) {
        if (value !== undefined && value !== null && value !== "") {
          url.searchParams.append(key, String(value));
        }
      }
    }
  }
  return url.toString();
}

async function toApiError(response: Response): Promise<ApiError> {
  let body: ApiErrorBody | undefined;
  try {
    body = (await response.json()) as ApiErrorBody;
  } catch {
    body = undefined;
  }
  return new ApiError(
    response.status,
    body?.error?.code ?? "http_error",
    body?.error?.message ?? (response.statusText || "Request failed"),
    body?.error?.details,
  );
}

let refreshInFlight: Promise<boolean> | null = null;

const REFRESH_LOCK = "dwbi-auth-refresh";

async function postRefresh(): Promise<boolean> {
  try {
    const response = await fetch(buildUrl("/auth/refresh"), {
      method: "POST",
      credentials: "include",
    });
    // Read the (small) body so the request completes instead of staying open.
    await response.arrayBuffer().catch(() => undefined);
    return response.ok;
  } catch {
    return false;
  }
}

/**
 * Run one refresh at a time across every tab of this browser. Tabs share the refresh
 * cookie, and the server treats a second use of an already-rotated token as theft and
 * ends the session; taking turns means each tab sends the latest token.
 */
async function refreshAcrossTabs(): Promise<boolean> {
  if (typeof navigator === "undefined" || !navigator.locks)
    return postRefresh();
  try {
    return await navigator.locks.request(REFRESH_LOCK, postRefresh);
  } catch {
    return false;
  }
}

/** Rotate the refresh-token cookie once, sharing a single request between concurrent callers. */
export async function refreshSession(): Promise<boolean> {
  refreshInFlight ??= refreshAcrossTabs().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

/** Public or session-ending endpoints: a 401 here must not trigger a refresh-and-retry. */
const NO_REFRESH_PATHS = [
  "/auth/login",
  "/auth/refresh",
  "/auth/logout",
  "/auth/signup",
  "/auth/password/forgot",
  "/auth/password/reset",
];

/**
 * Send a request with cookies (HttpOnly auth), serialising JSON or FormData. Retries once
 * after refreshing an expired session; an error envelope becomes an ApiError.
 */
async function send(path: string, options: RequestOptions): Promise<Response> {
  const {
    method = "GET",
    body,
    query,
    signal,
    skipAuthRefresh = false,
  } = options;
  const isFormData =
    typeof FormData !== "undefined" && body instanceof FormData;

  const response = await fetch(buildUrl(path, query), {
    method,
    credentials: "include",
    signal,
    headers:
      body !== undefined && !isFormData
        ? { "Content-Type": "application/json" }
        : undefined,
    body:
      body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
  });

  if (
    response.status === 401 &&
    !skipAuthRefresh &&
    !NO_REFRESH_PATHS.some((p) => path.startsWith(p)) &&
    (await refreshSession())
  ) {
    return send(path, { ...options, skipAuthRefresh: true });
  }
  if (!response.ok) throw await toApiError(response);
  return response;
}

/** Central helper for JSON endpoints. */
export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const response = await send(path, options);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const DEFAULT_FILENAME = "download.csv";

/** Fetch a file, with the name the server suggests for it. */
export async function apiDownload(
  path: string,
  query?: RequestOptions["query"],
  /** Sent as a POST when given. */
  body?: unknown,
): Promise<{ blob: Blob; filename: string }> {
  const response = await send(
    path,
    body === undefined ? { query } : { query, method: "POST", body },
  );
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1];
  return {
    blob: await response.blob(),
    filename: filename ?? DEFAULT_FILENAME,
  };
}

export const api = {
  get: <T>(
    path: string,
    query?: RequestOptions["query"],
    signal?: AbortSignal,
  ) => apiRequest<T>(path, { query, signal }),
  post: <T>(path: string, body?: unknown) =>
    apiRequest<T>(path, { method: "POST", body }),
  patch: <T>(path: string, body?: unknown) =>
    apiRequest<T>(path, { method: "PATCH", body }),
  delete: <T>(path: string) => apiRequest<T>(path, { method: "DELETE" }),
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong";
}
