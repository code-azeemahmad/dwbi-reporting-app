import { describe, expect, it } from "vitest";

import { loginSchema, safeNext } from "./login-form";

describe("safeNext", () => {
  it("keeps relative in-app paths", () => {
    expect(safeNext("/issues/1")).toBe("/issues/1");
  });

  it("keeps query and hash", () => {
    expect(safeNext("/issues?status=submitted#top")).toBe(
      "/issues?status=submitted#top",
    );
  });

  // Backslash and tab variants are normalized by URL parsers into protocol-relative URLs.
  it.each([
    "https://evil.example",
    "//evil.example",
    "/\\evil.example",
    "/\t/evil.example",
    "/\\/evil.example",
    "javascript:alert(1)",
    "",
    null,
  ])("falls back to the dashboard for %s", (value) => {
    expect(safeNext(value)).toBe("/dashboard");
  });
});

describe("loginSchema", () => {
  it("requires a valid email and a password", () => {
    expect(loginSchema.safeParse({ email: "x", password: "" }).success).toBe(
      false,
    );
    expect(
      loginSchema.safeParse({ email: "a@example.edu", password: "p" }).success,
    ).toBe(true);
  });
});
