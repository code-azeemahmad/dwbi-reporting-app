import { describe, expect, it } from "vitest";

import { uploadMaxMb } from "./config";

describe("uploadMaxMb", () => {
  it("uses the configured limit", () => {
    expect(uploadMaxMb("4")).toBe(4);
  });

  it.each([undefined, "", "0", "-1", "abc", "4.5"])(
    "falls back to 10 MB for %s",
    (raw) => {
      expect(uploadMaxMb(raw)).toBe(10);
    },
  );
});
