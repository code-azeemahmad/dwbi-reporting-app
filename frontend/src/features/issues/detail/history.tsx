"use client";

import { StatusBadge } from "@/components/shared/status-badge";
import { ErrorState, LoadingRows } from "@/components/shared/states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDateTime } from "@/lib/labels";
import type { IssueDetail } from "@/types/api";

import { useIssueAssignments, useIssueHistory } from "../api";

export function HistoryTimeline({ issueId }: { issueId: string }) {
  const history = useIssueHistory(issueId);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Status history</CardTitle>
      </CardHeader>
      <CardContent>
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
                  className="absolute top-1.5 -left-[25px] size-2.5 rounded-full border-2 border-background bg-primary"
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
                  <p className="mt-1 text-sm whitespace-pre-wrap">
                    “{h.reason}”
                  </p>
                )}
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}

export function AssignmentHistory({
  issue,
  visible,
}: {
  issue: IssueDetail;
  visible: boolean;
}) {
  const assignments = useIssueAssignments(issue.id, visible);
  if (!visible || !assignments.data?.length) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Assignments</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="space-y-3 text-sm">
          {assignments.data.map((a) => (
            <li key={a.id} className="rounded-md border p-3">
              <p>
                <span className="font-medium">{a.assignee.full_name}</span>{" "}
                assigned by {a.assigned_by.full_name}
              </p>
              <p className="text-xs text-muted-foreground">
                {formatDateTime(a.assigned_at)}
                {a.completed_at &&
                  ` · completed ${formatDateTime(a.completed_at)}`}
                {a.unassigned_at &&
                  ` · reassigned ${formatDateTime(a.unassigned_at)}`}
              </p>
              {a.notes && <p className="mt-1 whitespace-pre-wrap">{a.notes}</p>}
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
