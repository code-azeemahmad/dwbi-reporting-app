import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest, buildUrl } from "./api-client";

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
