import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  apiDownload,
  apiRequest,
  buildUrl,
  refreshSession,
  resolveAssetUrl,
} from "./api-client";

afterEach(() => vi.restoreAllMocks());

function jsonResponse(status: number, body: unknown) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("buildUrl", () => {
  it("adds repeated params and skips empty values", () => {
    const url = buildUrl("/issues", {
      status: ["submitted", "approved"],
      q: "",
      page: 2,
      missing: undefined,
    });
    expect(url).toBe(
      "http://localhost:8000/api/v1/issues?status=submitted&status=approved&page=2",
    );
  });
});

describe("resolveAssetUrl", () => {
  it("prefixes local signed paths with the API origin", () => {
    expect(resolveAssetUrl("/api/v1/files/abc.def")).toBe(
      "http://localhost:8000/api/v1/files/abc.def",
    );
  });

  it("keeps absolute Supabase signed URLs unchanged", () => {
    const url =
      "https://ref.supabase.co/storage/v1/object/sign/dwbi_project-images/images/a.png?token=t";
    expect(resolveAssetUrl(url)).toBe(url);
  });

  it.each([
    "javascript:alert(1)",
    "data:image/png;base64,AAAA",
    "//evil.example/x.png",
    "not a url",
  ])("refuses unsafe or malformed URL %s", (url) => {
    expect(resolveAssetUrl(url)).toBeUndefined();
  });
});

describe("apiRequest", () => {
  it("converts the error envelope into an ApiError", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse(409, {
        error: { code: "invalid_transition", message: "Nope", details: null },
      }),
    );

    const error = await apiRequest("/issues/x/status", {
      method: "PATCH",
      body: {},
    }).catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 409,
      code: "invalid_transition",
      message: "Nope",
    });
  });

  it("refreshes the session once on 401 and retries", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse(401, {}))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse(200, { ok: true }));

    const result = await apiRequest<{ ok: boolean }>("/auth/me");

    expect(result).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(String(fetchMock.mock.calls[1][0])).toContain("/auth/refresh");
    for (const call of fetchMock.mock.calls) {
      expect(call[1]).toMatchObject({ credentials: "include" });
    }
  });

  it("does not try to refresh for the login endpoint", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(401, {}));

    await expect(
      apiRequest("/auth/login", { method: "POST", body: {} }),
    ).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("apiDownload", () => {
  const file = () =>
    new Response("Room,Issues\r\n", {
      status: 200,
      headers: { "Content-Disposition": 'attachment; filename="by-room.csv"' },
    });

  it("returns the file and the name the server gave it", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(file());

    const result = await apiDownload("/analytics/export/by_room");

    expect(result.filename).toBe("by-room.csv");
    expect(result.blob.size).toBe("Room,Issues\r\n".length);
  });

  it("renews an expired session first, like every other request", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse(401, {}))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(file());

    await apiDownload("/analytics/export/by_room");

    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("reports the server's error instead of saving it as a file", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse(403, {
        error: { code: "permission_denied", message: "No" },
      }),
    );

    await expect(apiDownload("/analytics/export/x")).rejects.toMatchObject({
      code: "permission_denied",
    });
  });
});

describe("refreshSession", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("takes the cross-tab lock so tabs never rotate the same token twice", async () => {
    const request = vi.fn((_name: string, callback: () => Promise<boolean>) =>
      callback(),
    );
    vi.stubGlobal("navigator", { ...navigator, locks: { request } });
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(null, { status: 204 }),
    );

    await expect(refreshSession()).resolves.toBe(true);
    expect(request).toHaveBeenCalledWith(
      "dwbi-auth-refresh",
      expect.any(Function),
    );
  });

  it("shares one request between concurrent callers in a tab", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(null, { status: 204 }));

    const results = await Promise.all([refreshSession(), refreshSession()]);

    expect(results).toEqual([true, true]);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("reports failure when the server refuses the refresh", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(401, {}));

    await expect(refreshSession()).resolves.toBe(false);
  });
});
