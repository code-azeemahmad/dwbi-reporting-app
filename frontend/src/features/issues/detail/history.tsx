"use client";

import { StatusBadge } from "@/components/shared/status-badge";
import { ErrorState, LoadingRows } from "@/components/shared/states";
import { SectionCard } from "@/components/shared/section-card";
import { formatDateTime } from "@/lib/labels";

import { useIssueChanges, useIssueHistory } from "../api";
import { describeChange, mergeHistory, type HistoryItem } from "../history";

function HistoryRow({ item }: { item: HistoryItem }) {
  const { entry } = item;
  return (
    <li className="relative">
      <span
        aria-hidden
        className="absolute top-1.5 -left-[26px] size-3 rounded-full border-2 border-card bg-primary"
      />
      <div className="flex flex-wrap items-center gap-2">
        {item.kind === "status" ? (
          <StatusBadge status={item.entry.new_status} />
        ) : (
          <span className="text-sm font-medium">
            {describeChange(item.entry)}
          </span>
        )}
        <span className="text-sm">by {entry.changed_by.full_name}</span>
      </div>
      <time
        className="text-xs text-muted-foreground"
        dateTime={entry.created_at}
      >
        {formatDateTime(entry.created_at)}
      </time>
      {item.kind === "status" && item.entry.reason && (
        <p className="mt-1 text-sm whitespace-pre-wrap">
          “{item.entry.reason}”
        </p>
      )}
    </li>
  );
}

export function HistoryTimeline({ issueId }: { issueId: string }) {
  const history = useIssueHistory(issueId);
  const changes = useIssueChanges(issueId);
  const failed = [history, changes].filter((query) => query.isError);
  return (
    <SectionCard title="History">
      {failed.length > 0 ? (
        <ErrorState
          error={failed[0].error}
          onRetry={() => failed.forEach((query) => void query.refetch())}
        />
      ) : !history.data || !changes.data ? (
        <LoadingRows rows={3} label="Loading history" />
      ) : (
        <ol className="relative space-y-4 border-l pl-5">
          {mergeHistory(history.data, changes.data).map((item) => (
            <HistoryRow key={item.entry.id} item={item} />
          ))}
        </ol>
      )}
    </SectionCard>
  );
}
