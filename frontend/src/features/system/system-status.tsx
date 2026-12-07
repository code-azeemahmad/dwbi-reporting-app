"use client";

import { useQuery } from "@tanstack/react-query";

import { ApiError } from "@/lib/api-client";

import { fetchReadiness, systemKeys } from "./api";

/** Shows whether the API and its database are reachable. */
export function SystemStatus() {
  const query = useQuery({
    queryKey: systemKeys.readiness,
    queryFn: ({ signal }) => fetchReadiness(signal),
    retry: false,
  });

  if (query.isPending) {
    return (
      <p role="status" className="text-sm text-muted-foreground">
        Checking system status…
      </p>
    );
  }

  const unavailable =
    query.isError &&
    !(query.error instanceof ApiError && query.error.status === 503) &&
    "API unreachable";
  const dbDown =
    (query.error instanceof ApiError && query.error.status === 503) ||
    query.data?.database === "unreachable";

  if (unavailable || dbDown) {
    return (
      <div
        role="alert"
        className="flex items-center gap-3 text-sm text-destructive"
      >
        <span>
          {unavailable
            ? "Backend API is unreachable."
            : "Backend is up but the database is unreachable."}
        </span>
        <button
          type="button"
          onClick={() => query.refetch()}
          className="rounded-md border px-2 py-1 text-foreground hover:bg-muted"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <p role="status" className="text-sm text-muted-foreground">
      System status:{" "}
      <span className="font-medium text-foreground">operational</span>
    </p>
  );
}
