"use client";

import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";

import { api, ApiError, apiDownload, errorMessage } from "@/lib/api-client";
import type {
  AnalyticsReport,
  FilterChoices,
  PipelineStatus,
} from "@/types/analytics";

import type { Filters, TabId } from "./state";

// The warehouse changes only when the pipeline runs.
const STALE_TIME = 5 * 60_000;
export type ReportName = Exclude<TabId, "pipeline">;

export function isUnavailable(error: unknown): boolean {
  return error instanceof ApiError && error.code === "analytics_unavailable";
}

const shared = {
  staleTime: STALE_TIME,
  // A missing warehouse will not appear within seconds: say so at once.
  retry: (count: number, error: unknown) =>
    !isUnavailable(error) &&
    !(error instanceof ApiError && error.status < 500) &&
    count < 2,
};

export function useReport(name: ReportName, filters: Filters) {
  return useQuery({
    ...shared,
    queryKey: ["analytics", name, filters],
    queryFn: ({ signal }) =>
      api.get<AnalyticsReport>(`/analytics/${name}`, filters, signal),
    // Keep the charts in place while a changed filter loads.
    placeholderData: keepPreviousData,
  });
}

export function useFilterChoices(departmentId: string | undefined) {
  return useQuery({
    ...shared,
    queryKey: ["analytics", "filters", departmentId ?? "all"],
    queryFn: () =>
      api.get<FilterChoices>("/analytics/filters", {
        department_id: departmentId,
      }),
    placeholderData: keepPreviousData,
  });
}

export function usePipeline() {
  return useQuery({
    ...shared,
    queryKey: ["analytics", "pipeline"],
    queryFn: () => api.get<PipelineStatus>("/analytics/pipeline"),
  });
}

function save(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/** Download one table in full as CSV, with the filters that are on screen. */
export function useCsvDownload(filters: Filters) {
  return useMutation({
    mutationFn: (table: string) =>
      apiDownload(`/analytics/export/${table}`, filters),
    onSuccess: ({ blob, filename }) => save(blob, filename),
    onError: (error) => toast.error(errorMessage(error)),
  });
}
