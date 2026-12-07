import { describe, expect, it } from "vitest";

import { isReopen, transitionLabel } from "./labels";

describe("transitionLabel", () => {
  it("uses the normal verb for forward transitions", () => {
    expect(transitionLabel("submitted", "under_review")).toBe("Start review");
    expect(transitionLabel("resolved", "closed")).toBe("Close issue");
  });

  it("says Reopen when a resolved or closed issue goes back to review", () => {
    expect(transitionLabel("resolved", "under_review")).toBe("Reopen");
    expect(transitionLabel("closed", "under_review")).toBe("Reopen");
  });
});

describe("isReopen", () => {
  it("is true only for resolved/closed back to under review", () => {
    expect(isReopen("closed", "under_review")).toBe(true);
    expect(isReopen("resolved", "under_review")).toBe(true);
    expect(isReopen("submitted", "under_review")).toBe(false);
    expect(isReopen("resolved", "closed")).toBe(false);
  });
});
