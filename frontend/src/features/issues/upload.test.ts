import { describe, expect, it } from "vitest";

import { validateCapture, validateImageFile } from "./upload";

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

describe("validateCapture", () => {
  const video = (type: string, size = 1) =>
    new File([new Uint8Array(size)], "clip", { type });

  it.each(["video/mp4", "video/webm", "image/jpeg"])("accepts %s", (type) => {
    expect(validateCapture(video(type))).toBeNull();
  });

  it("rejects other formats and oversized videos", () => {
    expect(validateCapture(video("video/quicktime"))).toMatch(/not supported/);
    expect(validateCapture(video("video/mp4", 10 * 1024 * 1024 + 1))).toMatch(
      /10 MB/,
    );
  });

  it("keeps videos out of the photo picker", () => {
    expect(validateImageFile(video("video/mp4"))).toMatch(/JPEG, PNG/);
  });
});
