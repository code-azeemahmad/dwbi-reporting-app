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

  it("describes changes to the repair", () => {
    const workers = { old_value: "3", new_value: "5" };
    expect(describeChange(change({ field: "workers", ...workers }))).toBe(
      "Workers changed from 3 to 5",
    );
    const officers = { old_value: "Ali", new_value: "Sana" };
    expect(describeChange(change({ field: "officer", ...officers }))).toBe(
      "Moved from Ali to Sana",
    );
    const first = { old_value: "", new_value: "Ali" };
    expect(describeChange(change({ field: "officer", ...first }))).toBe(
      "Sent to Ali",
    );
    const start = { old_value: "", new_value: "3" };
    expect(describeChange(change({ field: "workers", ...start }))).toBe(
      "Workers allocated: 3",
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
