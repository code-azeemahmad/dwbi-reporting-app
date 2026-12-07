import { describe, expect, it } from "vitest";

import { groupByDay } from "./group";

const at = (y: number, m: number, d: number, h = 12) =>
  new Date(y, m - 1, d, h).toISOString();

describe("groupByDay", () => {
  const now = new Date(2026, 11, 7, 15);

  it("splits today from earlier and keeps order", () => {
    const items = [
      { id: "a", created_at: at(2026, 12, 7, 14) },
      { id: "b", created_at: at(2026, 12, 7, 9) },
      { id: "c", created_at: at(2026, 12, 6, 23) },
    ];
    const groups = groupByDay(items, now);
    expect(groups.map((g) => g.label)).toEqual(["Today", "Earlier"]);
    expect(groups[0].items.map((i) => i.id)).toEqual(["a", "b"]);
    expect(groups[1].items.map((i) => i.id)).toEqual(["c"]);
  });

  it("drops empty groups", () => {
    const groups = groupByDay([{ created_at: at(2026, 1, 1) }], now);
    expect(groups.map((g) => g.label)).toEqual(["Earlier"]);
    expect(groupByDay([], now)).toEqual([]);
  });

  it("treats the same date in a different year as earlier", () => {
    const groups = groupByDay([{ created_at: at(2025, 12, 7) }], now);
    expect(groups[0].label).toBe("Earlier");
  });
});
