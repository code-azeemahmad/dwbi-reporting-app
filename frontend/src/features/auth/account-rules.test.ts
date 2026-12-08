import { describe, expect, it } from "vitest";

import { splitList, toBody } from "@/features/admin/entity-column";
import { ApiError } from "@/lib/api-client";

import {
  accountErrorMessage,
  cleanCode,
  codeSchema,
  describeDevice,
  passwordPairSchema,
  retryAfterSeconds,
} from "./account-rules";
import { departmentHint, signupSchema } from "./signup-form";

describe("passwordPairSchema", () => {
  it("accepts a long enough password typed twice", () => {
    const result = passwordPairSchema.safeParse({
      password: "long-enough-pass",
      confirm: "long-enough-pass",
    });
    expect(result.success).toBe(true);
  });

  it("rejects short passwords", () => {
    const result = passwordPairSchema.safeParse({
      password: "short",
      confirm: "short",
    });
    expect(result.success).toBe(false);
  });

  it("reports a mismatch on the confirmation field", () => {
    const result = passwordPairSchema.safeParse({
      password: "long-enough-pass",
      confirm: "long-enough-typo",
    });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path).toEqual(["confirm"]);
  });
});

describe("codes", () => {
  it("keeps only the digits of a pasted code", () => {
    expect(cleanCode(" 123-456 ")).toBe("123456");
    expect(cleanCode("12345678")).toBe("123456");
  });

  it("requires exactly six digits", () => {
    expect(codeSchema.safeParse("042917").success).toBe(true);
    expect(codeSchema.safeParse("42917").success).toBe(false);
    expect(codeSchema.safeParse("abcdef").success).toBe(false);
  });
});

describe("describeDevice", () => {
  it.each([
    [
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Chrome on Windows",
    ],
    [
      "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/131.0 Safari/537.36 Edg/131.0",
      "Edge on Windows",
    ],
    [
      "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile Safari/604.1",
      "Safari on iOS",
    ],
    [
      "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0",
      "Firefox on Linux",
    ],
    ["python-httpx/0.28", "Unknown device"],
    [null, "Unknown device"],
  ])("%s → %s", (ua, expected) => {
    expect(describeDevice(ua)).toBe(expected);
  });
});

describe("accountErrorMessage", () => {
  it("shows the API's message for client errors", () => {
    const error = new ApiError(422, "invalid_code", "The code is incorrect.");
    expect(accountErrorMessage(error, "fallback")).toBe(
      "The code is incorrect.",
    );
  });

  it("shows that email is not configured", () => {
    const error = new ApiError(503, "email_unavailable", "Email is off.");
    expect(accountErrorMessage(error, "fallback")).toBe("Email is off.");
  });

  it("hides server and network failures behind the fallback", () => {
    expect(
      accountErrorMessage(new ApiError(500, "x", "Traceback"), "fallback"),
    ).toBe("fallback");
    expect(accountErrorMessage(new TypeError("fetch"), "fallback")).toBe(
      "fallback",
    );
  });
});

describe("retryAfterSeconds", () => {
  it("reads the wait from a rate-limit error", () => {
    const error = new ApiError(429, "rate_limited", "Wait", {
      resend_after_seconds: 42,
    });
    expect(retryAfterSeconds(error)).toBe(42);
  });

  it("is undefined for other errors", () => {
    expect(retryAfterSeconds(new ApiError(422, "x", "y"))).toBeUndefined();
    expect(
      retryAfterSeconds(new ApiError(429, "rate_limited", "Wait", null)),
    ).toBeUndefined();
  });
});

describe("signup helpers", () => {
  it("explains when no department accepts the email domain", () => {
    expect(
      departmentHint("me@gmail.com", {
        fetching: false,
        failed: false,
        options: [],
      }),
    ).toContain("@gmail.com");
  });

  it("asks for the email before departments are known", () => {
    expect(departmentHint("", { fetching: false, failed: false })).toMatch(
      /Enter your university email/,
    );
  });

  it("shows no hint once departments are listed", () => {
    expect(
      departmentHint("me@uni.edu", {
        fetching: false,
        failed: false,
        options: [{ id: "1", name: "CS" }],
      }),
    ).toBe("");
  });

  it("requires a department and matching passwords", () => {
    const base = {
      full_name: "A Teacher",
      email: "a@uni.edu",
      department_id: "dept",
      password: "long-enough-pass",
      confirm: "long-enough-pass",
    };
    expect(signupSchema.safeParse(base).success).toBe(true);
    expect(signupSchema.safeParse({ ...base, department_id: "" }).success).toBe(
      false,
    );
    expect(
      signupSchema.safeParse({ ...base, confirm: "different-pass" }).success,
    ).toBe(false);
  });
});

describe("admin list fields", () => {
  it("split domains on commas and spaces", () => {
    expect(splitList(" uet.edu.pk, cs.uet.edu.pk  x.edu,,")).toEqual([
      "uet.edu.pk",
      "cs.uet.edu.pk",
      "x.edu",
    ]);
    expect(splitList("")).toEqual([]);
  });

  it("send an empty list to close sign-up", () => {
    expect(
      toBody([{ name: "email_domains", label: "d", type: "list" }], {
        email_domains: " ",
      }),
    ).toEqual({ email_domains: [] });
  });
});
