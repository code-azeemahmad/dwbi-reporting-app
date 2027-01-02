import { describe, expect, it } from "vitest";

import { isReopen, roomLabel, transitionLabel } from "./labels";

describe("transitionLabel", () => {
  it("uses the normal verb for forward transitions", () => {
    expect(transitionLabel("submitted", "under_review")).toBe("Start review");
    expect(transitionLabel("resolved", "closed")).toBe("Close issue");
  });

  it("says Reopen when a resolved or closed issue goes back to review", () => {
    expect(transitionLabel("resolved", "under_review")).toBe("Reopen");
    expect(transitionLabel("closed", "under_review")).toBe("Reopen");
  });

  it("names giving an issue back after who does it", () => {
    expect(transitionLabel("assigned", "approved")).toBe("Take back");
    expect(transitionLabel("assigned", "approved", true)).toBe(
      "Return to chairman",
    );
  });

  it("tells starting alone from an officer starting", () => {
    expect(transitionLabel("approved", "in_progress")).toBe(
      "Start without maintenance",
    );
    expect(transitionLabel("assigned", "in_progress", true)).toBe("Start work");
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

describe("roomLabel", () => {
  it("does not repeat the kind of room", () => {
    expect(roomLabel("N4")).toBe("Room N4");
    expect(roomLabel("Lab 1")).toBe("Lab 1");
  });
});
