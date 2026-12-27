import { describe, expect, it } from "vitest";

import { formatValue, heatStep, HEAT_STEPS } from "./format";

describe("formatValue", () => {
  it("writes each unit the way people read it", () => {
    expect(formatValue(1234, "count")).toBe("1,234");
    expect(formatValue(7.5, "days")).toBe("7.5 days");
    expect(formatValue(1, "days")).toBe("1 day");
    expect(formatValue(48.2, "percent")).toBe("48.2%");
    expect(formatValue(58067000, "currency")).toBe("Rs 58,067,000");
  });

  it("shortens large amounts where space is tight", () => {
    expect(formatValue(58067000, "currency", { short: true })).toBe("Rs 58.1M");
    expect(formatValue(950, "currency", { short: true })).toBe("Rs 950");
  });

  it("shows a dash where there is no value", () => {
    expect(formatValue(null, "days")).toBe("–");
  });
});

describe("heatStep", () => {
  it("leaves empty cells uncoloured and gives the largest the darkest step", () => {
    expect(heatStep(0, 50)).toBeNull();
    expect(heatStep(null, 50)).toBeNull();
    expect(heatStep(1, 50)).toBe(0);
    expect(heatStep(50, 50)).toBe(HEAT_STEPS.length - 1);
  });
});
