"use client";

import { useMutation, useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import type {
  AskContext,
  AskResponse,
  AssistantStatus,
  ReportDraft,
} from "@/types/assistant";

// Asking for the status also loads a local model, which stays loaded for 15 minutes.
const STATUS_STALE_TIME = 10 * 60_000;

/** Questions about the data, or reports of a problem: a local model prepares for one. */
export function useAssistantStatus(use: "questions" | "reports" = "questions") {
  return useQuery({
    queryKey: ["assistant", "status", use],
    queryFn: () => api.get<AssistantStatus>("/assistant/status", { use }),
    staleTime: STATUS_STALE_TIME,
    retry: false,
  });
}

export interface Ask {
  question: string;
  previous: AskContext | null;
}

/** Asked once and never repeated by itself: every question counts towards a limit. */
export function useAsk() {
  return useMutation({
    mutationFn: (ask: Ask) => api.post<AskResponse>("/assistant/ask", ask),
  });
}

/** Turns what was said into a suggestion for the report form. Saves nothing. */
export function useReportDraft() {
  return useMutation({
    mutationFn: (text: string) =>
      api.post<ReportDraft>("/assistant/report-draft", { text }),
  });
}
