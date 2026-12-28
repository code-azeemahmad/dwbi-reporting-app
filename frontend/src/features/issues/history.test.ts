import { describe, expect, it } from "vitest";

import type { IssueChange, StatusHistoryEntry } from "@/types/api";

import { describeChange, mergeHistory } from "./history";

const person = { id: "u1", full_name: "Test Chairman" };
const status = (id: string, created_at: string): StatusHistoryEntry => ({
  id,
  old_status: null,
  new_status: "submitted",
  reason: null,
  changed_by: person,
  created_at,
});
const change = (extra: Partial<IssueChange> = {}): IssueChange => ({
  id: "c1",
  field: "priority",
  old_value: "medium",
  new_value: "critical",
  changed_by: person,
  created_at: "2026-12-28T10:00:00Z",
  ...extra,
});

describe("mergeHistory", () => {
  it("puts status changes and edits in the order they happened", () => {
    const merged = mergeHistory(
      [
        status("s1", "2026-12-28T09:00:00Z"),
        status("s2", "2026-12-28T10:00:00.5Z"),
      ],
      [change()],
    );

    expect(merged.map((item) => item.entry.id)).toEqual(["s1", "c1", "s2"]);
  });
});

describe("describeChange", () => {
  it("names priorities as the rest of the app does", () => {
    expect(describeChange(change())).toBe(
      "Priority changed from Medium to Critical",
    );
  });

  it("shows category names as they were", () => {
    const moved = change({
      field: "category",
      old_value: "Furniture",
      new_value: "Electrical",
    });
    expect(describeChange(moved)).toBe(
      "Category changed from Furniture to Electrical",
    );
  });
});
