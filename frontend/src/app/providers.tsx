"use client";

import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { authKeys } from "@/features/auth/api";
import {
  handleAuthEventFromOtherTab,
  handleSessionLoss,
  reloadPagesRestoredFromCache,
  subscribeToAuthEvents,
} from "@/features/auth/session";
import { ApiError } from "@/lib/api-client";

function shouldRetry(failureCount: number, error: unknown): boolean {
  // Never retry client errors (auth, permission, validation, not found).
  if (error instanceof ApiError && error.status >= 400 && error.status < 500)
    return false;
  return failureCount < 2;
}

function makeQueryClient(): QueryClient {
  // Any request whose session turned out to be gone signs out once, app-wide.
  const onError = (error: unknown) =>
    handleSessionLoss(
      error,
      () => client.getQueryData(authKeys.me) !== undefined,
    );
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: shouldRetry,
        refetchOnWindowFocus: false,
      },
      mutations: { retry: false },
    },
  });
  return client;
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(makeQueryClient);
  // Follow sign-in and sign-out in the browser's other tabs.
  useEffect(() => subscribeToAuthEvents(handleAuthEventFromOtherTab), []);
  useEffect(() => reloadPagesRestoredFromCache(), []);
  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}
