import { z } from "zod";

import { ApiError } from "@/lib/api-client";

/** Mirrors the API: 10–128 characters (surrounding spaces are ignored, as at sign-in). */
export const PASSWORD_MIN = 10;
export const PASSWORD_MAX = 128;
export const CODE_LENGTH = 6;

export const newPasswordSchema = z
  .string()
  .trim()
  .min(PASSWORD_MIN, `Use at least ${PASSWORD_MIN} characters`)
  .max(PASSWORD_MAX, `Use at most ${PASSWORD_MAX} characters`);

export const codeSchema = z
  .string()
  .regex(/^\d{6}$/, `Enter the ${CODE_LENGTH}-digit code from the email`);

/** A new password typed twice. */
export const passwordPairSchema = z
  .object({ password: newPasswordSchema, confirm: z.string() })
  .refine((v) => v.password.trim() === v.confirm.trim(), {
    message: "The passwords do not match",
    path: ["confirm"],
  });

/** Keep digits only (pasted codes often carry spaces or dashes), at most 6. */
export function cleanCode(input: string): string {
  return input.replace(/\D/g, "").slice(0, CODE_LENGTH);
}

const BROWSERS: [RegExp, string][] = [
  [/Edg\//, "Edge"],
  [/OPR\/|Opera/, "Opera"],
  [/Firefox\//, "Firefox"],
  [/Chrome\/|CriOS\//, "Chrome"],
  [/Safari\//, "Safari"],
];
const SYSTEMS: [RegExp, string][] = [
  [/Android/, "Android"],
  [/iPhone|iPad|iPod/, "iOS"],
  [/Windows/, "Windows"],
  [/Mac OS X|Macintosh/, "macOS"],
  [/CrOS/, "ChromeOS"],
  [/Linux/, "Linux"],
];

/** "Chrome on Windows" from a User-Agent string; "Unknown device" if unrecognised. */
export function describeDevice(userAgent: string | null): string {
  if (!userAgent) return "Unknown device";
  const browser = BROWSERS.find(([re]) => re.test(userAgent))?.[1];
  const system = SYSTEMS.find(([re]) => re.test(userAgent))?.[1];
  if (browser && system) return `${browser} on ${system}`;
  return browser ?? system ?? "Unknown device";
}

/**
 * User-facing message for account requests. The API's 4xx and email-unavailable
 * messages are written for people, so they are shown as-is; anything else (server
 * errors, network failures) gets the calm fallback.
 */
export function accountErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    if (error.status >= 400 && error.status < 500) return error.message;
    if (error.code === "email_unavailable") return error.message;
  }
  return fallback;
}

/** Seconds to wait before another code may be requested, if the API said so. */
export function retryAfterSeconds(error: unknown): number | undefined {
  if (!(error instanceof ApiError) || error.status !== 429) return undefined;
  const details = error.details as { resend_after_seconds?: unknown } | null;
  const value = details?.resend_after_seconds;
  return typeof value === "number" && value > 0 ? value : undefined;
}
