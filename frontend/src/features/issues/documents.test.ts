import { describe, expect, it } from "vitest";

import { UPLOAD_MAX_BYTES } from "@/lib/config";

import { pdfProblem } from "./documents";

const file = (name: string, type: string, size = 100) =>
  new File([new Uint8Array(size)], name, { type });

describe("pdfProblem", () => {
  it("accepts a PDF within the size limit", () => {
    expect(pdfProblem(file("quote.pdf", "application/pdf"))).toBeNull();
  });

  it("rejects other file types", () => {
    expect(pdfProblem(file("quote.docx", "application/msword"))).toMatch(/PDF/);
    expect(pdfProblem(file("photo.png", "image/png"))).toMatch(/PDF/);
  });

  it("rejects empty and oversized files", () => {
    expect(pdfProblem(file("empty.pdf", "application/pdf", 0))).toMatch(
      /empty/,
    );
    expect(
      pdfProblem(file("big.pdf", "application/pdf", UPLOAD_MAX_BYTES + 1)),
    ).toMatch(/10 MB/);
  });
});
