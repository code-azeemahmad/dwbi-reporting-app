"use client";

import { useMutation, useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import type {
  AskContext,
  AskResponse,
  AssistantStatus,
} from "@/types/assistant";

// Asking for the status also loads a local model, which stays loaded for 15 minutes.
const STATUS_STALE_TIME = 10 * 60_000;

export function useAssistantStatus() {
  return useQuery({
    queryKey: ["assistant", "status"],
    queryFn: () => api.get<AssistantStatus>("/assistant/status"),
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
