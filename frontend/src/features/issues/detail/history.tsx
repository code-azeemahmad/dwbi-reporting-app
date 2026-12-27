"use client";

import { StatusBadge } from "@/components/shared/status-badge";
import { ErrorState, LoadingRows } from "@/components/shared/states";
import { SectionCard } from "@/components/shared/section-card";
import { formatDateTime } from "@/lib/labels";

import { useIssueHistory } from "../api";

export function HistoryTimeline({ issueId }: { issueId: string }) {
  const history = useIssueHistory(issueId);
  return (
    <SectionCard title="Status history">
      {history.isPending ? (
        <LoadingRows rows={3} label="Loading history" />
      ) : history.error ? (
        <ErrorState error={history.error} onRetry={() => history.refetch()} />
      ) : (
        <ol className="relative space-y-4 border-l pl-5">
          {history.data.map((h) => (
            <li key={h.id} className="relative">
              <span
                aria-hidden
                className="absolute top-1.5 -left-[26px] size-3 rounded-full border-2 border-card bg-primary"
              />
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={h.new_status} />
                <span className="text-sm">by {h.changed_by.full_name}</span>
              </div>
              <time
                className="text-xs text-muted-foreground"
                dateTime={h.created_at}
              >
                {formatDateTime(h.created_at)}
              </time>
              {h.reason && (
                <p className="mt-1 text-sm whitespace-pre-wrap">“{h.reason}”</p>
              )}
            </li>
          ))}
        </ol>
      )}
    </SectionCard>
  );
}
