"use client";

import { toast } from "sonner";

import { PageHeader } from "@/components/shared/page-header";
import {
  DelayedBadge,
  PriorityBadge,
  StatusBadge,
} from "@/components/shared/status-badge";
import { ErrorState, LoadingRows } from "@/components/shared/states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import { useMe } from "@/features/auth/api";
import { ApiError, errorMessage } from "@/lib/api-client";
import { formatDateTime, PRIORITIES, PRIORITY_LABELS } from "@/lib/labels";
import type {
  IssueDetail as Issue,
  IssueImage,
  IssuePriority,
} from "@/types/api";

import { useIssue, useUpdateIssue } from "../api";
import { AssignPanel } from "./assign-panel";
import { Comments } from "./comments";
import { EditIssueDialog } from "./edit-dialog";
import { AssignmentHistory, HistoryTimeline } from "./history";
import { ImageGallery } from "./image-gallery";
import { WorkflowActions } from "./workflow-actions";

function Detail({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <dt className="text-xs font-medium text-muted-foreground uppercase">
        {label}
      </dt>
      <dd className="mt-0.5 text-sm">{children}</dd>
    </div>
  );
}

function PriorityControl({ issue }: { issue: Issue }) {
  const update = useUpdateIssue(issue.id);
  if (!issue.permissions.can_set_priority)
    return <PriorityBadge priority={issue.priority} />;
  return (
    <div className="w-36">
      <label htmlFor="priority-select" className="sr-only">
        Priority
      </label>
      <NativeSelect
        id="priority-select"
        value={issue.priority}
        disabled={update.isPending}
        onChange={(e) =>
          update.mutate(
            { priority: e.target.value as IssuePriority },
            {
              onSuccess: () => toast.success("Priority updated"),
              onError: (error) => toast.error(errorMessage(error)),
            },
          )
        }
      >
        {PRIORITIES.map((p) => (
          <option key={p} value={p}>
            {PRIORITY_LABELS[p]}
          </option>
        ))}
      </NativeSelect>
    </div>
  );
}

function location(issue: Issue): string {
  const parts = [
    issue.building?.name,
    issue.floor?.name,
    issue.room && `Room ${issue.room.name}`,
  ].filter(Boolean);
  return parts.length ? parts.join(" · ") : "Department-wide";
}

export function IssueDetail({ id }: { id: string }) {
  const { data: me } = useMe();
  const query = useIssue(id);
  if (query.isPending) return <LoadingRows rows={8} label="Loading issue" />;
  if (query.error) {
    const notFound =
      query.error instanceof ApiError && query.error.status === 404;
    return notFound ? (
      <ErrorState
        error={
          new Error(
            "This issue does not exist or you do not have access to it.",
          )
        }
      />
    ) : (
      <ErrorState error={query.error} onRetry={() => query.refetch()} />
    );
  }
  const issue = query.data;
  const staffView =
    issue.permissions.can_comment_internal ||
    issue.permissions.allowed_transitions.length > 0;
  // Mirrors the API rule: managers may remove any image; reporters their own before review.
  const canDelete = (image: IssueImage) =>
    issue.permissions.can_remove_any_image ||
    (issue.permissions.can_edit && image.uploaded_by.id === me?.id);

  return (
    <>
      <PageHeader
        title={issue.title}
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          {
            label: "Issues",
            href: issue.reporter.id === me?.id ? "/reports" : "/issues",
          },
          { label: issue.issue_number },
        ]}
        actions={
          <>
            <EditIssueDialog issue={issue} />
            <WorkflowActions issue={issue} />
          </>
        }
      />
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm text-muted-foreground">
          {issue.issue_number}
        </span>
        <StatusBadge status={issue.status} />
        <PriorityControl issue={issue} />
        {issue.is_delayed && <DelayedBadge />}
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Description</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm whitespace-pre-wrap">{issue.description}</p>
            </CardContent>
          </Card>
          <ImageGallery issue={issue} canDelete={canDelete} />
          <Comments issue={issue} />
        </div>
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Details</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-3">
                <Detail label="Department">{issue.department.name}</Detail>
                <Detail label="Location">{location(issue)}</Detail>
                <Detail label="Category">{issue.category.name}</Detail>
                <Detail label="Reported by">{issue.reporter.full_name}</Detail>
                <Detail label="Reported">
                  {formatDateTime(issue.created_at)}
                </Detail>
                <Detail label="Assigned to">
                  {issue.current_assignee?.full_name ?? "Not assigned"}
                </Detail>
                {issue.resolved_at && (
                  <Detail label="Resolved">
                    {formatDateTime(issue.resolved_at)}
                  </Detail>
                )}
                {issue.closed_at && (
                  <Detail label="Closed">
                    {formatDateTime(issue.closed_at)}
                  </Detail>
                )}
                {issue.duplicate_of && (
                  <Detail label="Duplicate of">
                    {issue.duplicate_of.issue_number}
                  </Detail>
                )}
                {issue.category.is_financial && (
                  <>
                    <Detail label="Estimated cost">
                      {issue.estimated_cost ?? "—"}
                    </Detail>
                    <Detail label="Requested budget">
                      {issue.requested_budget ?? "—"}
                    </Detail>
                    <Detail label="Justification">
                      {issue.justification ?? "—"}
                    </Detail>
                  </>
                )}
              </dl>
            </CardContent>
          </Card>
          <AssignPanel issue={issue} />
          <HistoryTimeline issueId={issue.id} />
          <AssignmentHistory issue={issue} visible={staffView} />
        </div>
      </div>
    </>
  );
}
