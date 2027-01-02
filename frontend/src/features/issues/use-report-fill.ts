"use client";

import { useState } from "react";
import { useWatch, type UseFormReturn } from "react-hook-form";

import type { Category } from "@/types/api";
import type { DraftPlace, ReportDraft } from "@/types/assistant";

import type { IssueFormValues } from "./issue-form-schema";
import {
  fillFromDraft,
  placeIsFilled,
  placeValues,
  type Filled,
} from "./report-draft";

/** Fills the form from a drafted report, and knows which fields still hold that text. */
export function useReportFill(
  form: UseFormReturn<IssueFormValues>,
  categories: Category[] | undefined,
) {
  const [last, setLast] = useState<Filled>({});
  const current = useWatch({ control: form.control }) as IssueFormValues;
  const categoryOf = (id: string) => categories?.find((c) => c.id === id);

  const put = (values: Filled) => {
    for (const [field, value] of Object.entries(values))
      form.setValue(field as keyof Filled, value, {
        shouldDirty: true,
        shouldValidate: form.formState.isSubmitted,
      });
    if (values.category_id)
      form.setValue(
        "is_financial",
        !!categoryOf(values.category_id)?.is_financial,
      );
    setLast((before) => ({ ...before, ...values }));
  };

  return {
    fill: (draft: ReportDraft): string[] => {
      const now = form.getValues();
      const { values, kept } = fillFromDraft(
        draft,
        now,
        last,
        categoryOf(now.category_id),
      );
      put(values);
      return kept;
    },
    choosePlace: (place: DraftPlace) => put(placeValues(place)),
    isFilled: (field: "category_id" | "priority" | "title" | "description") =>
      !!last[field] && current[field] === last[field],
    isPlaceFilled: placeIsFilled(current, last),
  };
}
