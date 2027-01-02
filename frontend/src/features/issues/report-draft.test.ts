import { describe, expect, it } from "vitest";

import type { Category } from "@/types/api";
import type { ReportDraft } from "@/types/assistant";

import type { IssueFormValues } from "./issue-form-schema";
import { fillFromDraft, placeIsFilled } from "./report-draft";

const draft: ReportDraft = {
  place: {
    department_id: "d1",
    building_id: "b1",
    floor_id: "f1",
    room_id: null,
    label: "CS Labs · First Floor",
  },
  place_options: [],
  place_note: null,
  category_id: "c1",
  priority: "high",
  title: "Fan is noisy",
  description: "The fan is noisy.",
  written_by_model: true,
};
const empty: IssueFormValues = {
  department_id: "d1",
  building_id: "",
  floor_id: "",
  room_id: "",
  category_id: "",
  title: "",
  description: "",
  priority: "medium",
  is_financial: false,
};
const lighting = {
  template_title: "Lights not working",
  template_description: "One or more lights are off.",
} as Category;

describe("fillFromDraft", () => {
  it("fills an empty form", () => {
    const { values, kept } = fillFromDraft(draft, empty, {}, undefined);
    expect(values).toEqual({
      department_id: "d1",
      building_id: "b1",
      floor_id: "f1",
      room_id: "",
      category_id: "c1",
      priority: "high",
      title: "Fan is noisy",
      description: "The fan is noisy.",
    });
    expect(kept).toEqual([]);
    expect(placeIsFilled({ ...empty, ...values }, values)).toBe(true);
  });

  it("keeps everything the reporter entered, and says so", () => {
    const typed: IssueFormValues = {
      ...empty,
      building_id: "b2",
      category_id: "c2",
      priority: "low",
      title: "My title",
      description: "My text",
    };
    const { values, kept } = fillFromDraft(draft, typed, {}, lighting);
    expect(values).toEqual({});
    expect(kept).toEqual([
      "place",
      "category",
      "priority",
      "title",
      "description",
    ]);
  });

  it("replaces ready-made text and what an earlier draft filled in", () => {
    const first = fillFromDraft(draft, empty, {}, undefined).values;
    const now: IssueFormValues = {
      ...empty,
      ...first,
      title: lighting.template_title ?? "",
      description: "The fan is noisy. Since Monday.",
    };
    const again = { ...draft, title: "Fan is loud", description: "Loud." };
    const { values, kept } = fillFromDraft(again, now, first, lighting);
    expect(values.title).toBe("Fan is loud");
    expect(values.building_id).toBe("b1");
    expect(kept).toEqual(["description"]);
  });

  it("keeps a priority and a department that were chosen", () => {
    const first = fillFromDraft(draft, empty, {}, undefined).values;
    const lowered = { ...empty, ...first, priority: "medium" } as const;
    expect(fillFromDraft(draft, lowered, first, undefined).kept).toEqual([
      "priority",
    ]);
    const elsewhere = { ...empty, department_id: "d2" };
    const { values, kept } = fillFromDraft(draft, elsewhere, {}, undefined);
    expect(values).not.toHaveProperty("department_id");
    expect(kept).toEqual(["place"]);
  });

  it("clears an earlier place once the report contradicts itself", () => {
    const first = fillFromDraft(draft, empty, {}, undefined).values;
    const now = { ...empty, ...first } as IssueFormValues;
    const unclear = {
      ...draft,
      place: null,
      place_options: [draft.place!, { ...draft.place!, building_id: "b2" }],
    };
    expect(fillFromDraft(unclear, now, first, undefined).values).toMatchObject({
      building_id: "",
      floor_id: "",
    });
    const chosen = { ...now, building_id: "b3" };
    expect(
      fillFromDraft(unclear, chosen, first, undefined).values,
    ).not.toHaveProperty("building_id");
  });

  it("leaves the place alone when none was understood", () => {
    const { values } = fillFromDraft(
      { ...draft, place: null },
      { ...empty, building_id: "b2" },
      {},
      undefined,
    );
    expect(values).not.toHaveProperty("building_id");
  });
});
