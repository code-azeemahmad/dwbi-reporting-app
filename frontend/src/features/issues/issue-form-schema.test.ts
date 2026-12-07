import { describe, expect, it } from "vitest";

import { issueFormSchema, toPayload } from "./issue-form-schema";

const base = {
  department_id: "d",
  building_id: "b",
  floor_id: "f",
  room_id: "",
  category_id: "c",
  title: "Broken fan",
  description: "It does not spin",
  priority: "medium" as const,
  is_financial: false,
  estimated_cost: "",
  requested_budget: "",
  justification: "",
};

describe("issueFormSchema", () => {
  it("requires building and floor for normal issues", () => {
    const result = issueFormSchema.safeParse({
      ...base,
      building_id: "",
      floor_id: "",
    });
    expect(result.success).toBe(false);
    const paths = result.error?.issues.map((i) => i.path[0]);
    expect(paths).toEqual(expect.arrayContaining(["building_id", "floor_id"]));
  });

  it("allows a department-wide financial request without location", () => {
    const result = issueFormSchema.safeParse({
      ...base,
      is_financial: true,
      building_id: "",
      floor_id: "",
      estimated_cost: "1500.50",
    });
    expect(result.success).toBe(true);
  });

  it("rejects malformed money amounts", () => {
    const result = issueFormSchema.safeParse({
      ...base,
      is_financial: true,
      estimated_cost: "12,00",
    });
    expect(result.success).toBe(false);
  });

  it("drops financial fields and empty ids from the payload of normal issues", () => {
    const payload = toPayload({ ...base, estimated_cost: "10" }, ["u1"]);
    expect(payload).toMatchObject({
      room_id: null,
      estimated_cost: null,
      upload_ids: ["u1"],
    });
  });
});
