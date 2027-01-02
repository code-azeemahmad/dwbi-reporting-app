import type { Category } from "@/types/api";
import type { DraftPlace, ReportDraft } from "@/types/assistant";

import { isTemplateText } from "./category-template";
import type { IssueFormValues } from "./issue-form-schema";

/**
 * Putting a drafted report into the form. As with ready-made category text, nothing the
 * reporter typed or chose is ever overwritten; only what an earlier draft filled in is.
 */

const PLACE_FIELDS = [
  "department_id",
  "building_id",
  "floor_id",
  "room_id",
] as const;
const DEFAULT_PRIORITY = "medium";

export type Filled = Partial<
  Pick<
    IssueFormValues,
    | (typeof PLACE_FIELDS)[number]
    | "category_id"
    | "priority"
    | "title"
    | "description"
  >
>;

export function placeValues(place: DraftPlace): Filled {
  return {
    department_id: place.department_id,
    building_id: place.building_id,
    floor_id: place.floor_id ?? "",
    room_id: place.room_id ?? "",
  };
}

/** Whether the place in the form is still the one that was filled in. */
export function placeIsFilled(current: IssueFormValues, last: Filled): boolean {
  return (
    !!last.building_id &&
    PLACE_FIELDS.every((f) => (current[f] ?? "") === last[f])
  );
}

export interface Fill {
  values: Filled;
  /** What the reporter had already entered, in words. */
  kept: string[];
}

export function fillFromDraft(
  draft: ReportDraft,
  current: IssueFormValues,
  last: Filled,
  category: Category | undefined,
): Fill {
  const values: Filled = {};
  const kept: string[] = [];
  const isFree = (field: "category_id" | "title" | "description") =>
    !current[field].trim() || current[field] === last[field];

  if (draft.place) {
    const otherDepartment =
      !!current.department_id &&
      current.department_id !== draft.place.department_id;
    const isFreePlace = !current.building_id && !otherDepartment;
    if (isFreePlace || placeIsFilled(current, last))
      Object.assign(values, placeValues(draft.place));
    else kept.push("place");
  } else if (draft.place_options.length > 0 && placeIsFilled(current, last)) {
    // The place of an earlier draft is now in doubt.
    Object.assign(values, { building_id: "", floor_id: "", room_id: "" });
  }
  if (draft.category_id) {
    if (isFree("category_id")) values.category_id = draft.category_id;
    else if (current.category_id !== draft.category_id) kept.push("category");
  }
  if (draft.priority) {
    if (current.priority === (last.priority ?? DEFAULT_PRIORITY))
      values.priority = draft.priority;
    else if (current.priority !== draft.priority) kept.push("priority");
  }
  for (const field of ["title", "description"] as const) {
    const text = draft[field];
    if (!text) continue;
    const template = category?.[`template_${field}`] ?? null;
    if (isFree(field) || isTemplateText(current[field], template))
      values[field] = text;
    else kept.push(field);
  }
  return { values, kept };
}
