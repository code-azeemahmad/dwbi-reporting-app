import { describe, expect, it } from "vitest";

import { validateImageFile } from "./upload";

describe("validateImageFile", () => {
  it("accepts supported image types", () => {
    expect(
      validateImageFile(new File(["x"], "a.png", { type: "image/png" })),
    ).toBeNull();
  });

  it("rejects other types", () => {
    expect(
      validateImageFile(new File(["x"], "a.gif", { type: "image/gif" })),
    ).toMatch(/JPEG, PNG and WebP/);
  });

  it("rejects files over 10 MB", () => {
    const big = new File([new Uint8Array(10 * 1024 * 1024 + 1)], "big.jpg", {
      type: "image/jpeg",
    });
    expect(validateImageFile(big)).toMatch(/10 MB/);
  });
});
