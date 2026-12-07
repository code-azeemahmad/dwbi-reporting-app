import { describe, expect, it } from "vitest";

import { activeFilterChips, CLEARABLE_FILTERS } from "./filter-chips";

const categoryName = (id: string) => (id === "c1" ? "Plumbing" : undefined);

describe("activeFilterChips", () => {
  it("returns no chips when nothing is filtered", () => {
    expect(activeFilterChips({ sort: "-created_at" }, categoryName)).toEqual(
      [],
    );
  });

  it("labels every active filter in words", () => {
    const chips = activeFilterChips(
      {
        q: "leak",
        status: ["under_review"],
        priority: ["critical"],
        category_id: "c1",
        delayed: true,
      },
      categoryName,
    );
    expect(chips.map((c) => c.label)).toEqual([
      "Search: “leak”",
      "Status: Under review",
      "Priority: Critical",
      "Category: Plumbing",
      "Delayed only",
    ]);
  });

  it("removes one status and keeps the others", () => {
    const chips = activeFilterChips(
      { status: ["submitted", "under_review", "approved"] },
      categoryName,
    );
    const underReview = chips.find((c) => c.key === "status-under_review");
    expect(underReview?.remove).toEqual({
      status: ["submitted", "approved"],
    });
  });

  it("falls back to a generic label for an unknown category", () => {
    const [chip] = activeFilterChips({ category_id: "zzz" }, categoryName);
    expect(chip.label).toBe("Category: Selected");
    expect(chip.remove).toEqual({ category_id: null });
  });

  it("clear all resets search and every filter, but not sorting", () => {
    expect(CLEARABLE_FILTERS).toEqual({
      status: null,
      priority: null,
      category_id: null,
      q: null,
      delayed: null,
    });
    expect(CLEARABLE_FILTERS).not.toHaveProperty("sort");
  });
});
