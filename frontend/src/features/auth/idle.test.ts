import { beforeEach, describe, expect, it } from "vitest";

import {
  ACTIVITY_STORAGE_KEY,
  idleState,
  readLastActivity,
  recordActivity,
  resetIdleTrackingForTests,
} from "./idle";

const MINUTE = 60_000;
const TIMEOUT = 30 * MINUTE;

describe("idleState", () => {
  it("is active well before the timeout", () => {
    expect(idleState(28 * MINUTE, 0, TIMEOUT)).toEqual({ phase: "active" });
  });

  it("warns in the last minute, counting down seconds", () => {
    expect(idleState(29 * MINUTE, 0, TIMEOUT)).toEqual({
      phase: "warning",
      secondsLeft: 60,
    });
    expect(idleState(30 * MINUTE - 1_500, 0, TIMEOUT)).toEqual({
      phase: "warning",
      secondsLeft: 2,
    });
  });

  it("expires at the timeout", () => {
    expect(idleState(30 * MINUTE, 0, TIMEOUT)).toEqual({ phase: "expired" });
  });

  it("keeps the warning shorter than a very short timeout", () => {
    expect(idleState(10_000, 0, 60_000)).toEqual({ phase: "active" });
    expect(idleState(31_000, 0, 60_000).phase).toBe("warning");
  });
});

describe("activity tracking", () => {
  beforeEach(() => {
    window.localStorage.clear();
    resetIdleTrackingForTests();
  });

  it("records activity for every tab to see", () => {
    recordActivity(1_000_000, true);

    expect(window.localStorage.getItem(ACTIVITY_STORAGE_KEY)).toBe("1000000");
    expect(readLastActivity()).toBe(1_000_000);
  });

  it("counts activity in another tab", () => {
    recordActivity(1_000_000, true);
    window.localStorage.setItem(ACTIVITY_STORAGE_KEY, "2000000");

    expect(readLastActivity()).toBe(2_000_000);
  });

  it("throttles writes unless forced", () => {
    recordActivity(1_000_000, true);
    recordActivity(1_001_000);
    expect(readLastActivity()).toBe(1_000_000);

    recordActivity(1_001_000, true);
    expect(readLastActivity()).toBe(1_001_000);
  });

  it("ignores a corrupted stored value", () => {
    window.localStorage.setItem(ACTIVITY_STORAGE_KEY, "garbage");

    expect(readLastActivity()).toBe(0);
  });
});
