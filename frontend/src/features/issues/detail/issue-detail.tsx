"use client";

import { toast } from "sonner";

import { DescriptionList } from "@/components/shared/description-list";
import { PageHeader } from "@/components/shared/page-header";
import { SectionCard } from "@/components/shared/section-card";
import {
  DelayedBadge,
  PriorityBadge,
  StatusBadge,
} from "@/components/shared/status-badge";
import { ErrorState, LoadingRows } from "@/components/shared/states";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { useMe } from "@/features/auth/api";
import { ApiError, errorMessage } from "@/lib/api-client";
import { formatDateTime, PRIORITIES, PRIORITY_LABELS } from "@/lib/labels";
import type {
  IssueDetail as Issue,
  IssueImage,
  IssuePriority,
  IssueStatus,
} from "@/types/api";

import { useIssue, useUpdateIssue } from "../api";
import { AssignPanel } from "./assign-panel";
import { Comments } from "./comments";
import { EditIssueDialog } from "./edit-dialog";
import { AssignmentHistory, HistoryTimeline } from "./history";
import { Documents } from "./documents";
import { ImageGallery } from "./image-gallery";
import { WorkflowActions } from "./workflow-actions";

/** Next-step guidance shown beside the workflow buttons (recognition over recall). */
const NEXT_STEP: Partial<Record<IssueStatus, string>> = {
  submitted: "New report: start a review, or decide on it now.",
  under_review: "Decide whether this issue will be fixed.",
  approved: "Assign it to maintenance staff.",
  assigned: "Waiting for the assignee to start work.",
  in_progress: "Work is under way.",
  resolved: "Check the fix, then close the issue.",
};

/** An editable priority, labelled separately so it is never mistaken for a badge. */
function PriorityControl({ issue }: { issue: Issue }) {
  const update = useUpdateIssue(issue.id);
  if (!issue.permissions.can_set_priority) return null;
  return (
    <div className="flex flex-col gap-1.5 sm:w-44">
      <Label
        htmlFor="priority-select"
        className="text-xs text-muted-foreground"
      >
        Priority
      </Label>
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
  // Mirrors the API rule for images and documents: managers may remove any;
  // reporters their own before review.
  const canDelete = (image: IssueImage) =>
    issue.permissions.can_remove_any_image ||
    (issue.permissions.can_edit && image.uploaded_by.id === me?.id);

  const details = [
    { label: "Department", value: issue.department.name },
    { label: "Location", value: location(issue) },
    { label: "Category", value: issue.category.name },
    { label: "Reported by", value: issue.reporter.full_name },
    { label: "Reported", value: formatDateTime(issue.created_at) },
    {
      label: "Assigned to",
      value: issue.current_assignee?.full_name ?? (
        <span className="text-muted-foreground">Not assigned yet</span>
      ),
    },
    ...(issue.resolved_at
      ? [{ label: "Resolved", value: formatDateTime(issue.resolved_at) }]
      : []),
    ...(issue.closed_at
      ? [{ label: "Closed", value: formatDateTime(issue.closed_at) }]
      : []),
    ...(issue.duplicate_of
      ? [{ label: "Duplicate of", value: issue.duplicate_of.issue_number }]
      : []),
    ...(issue.category.is_financial
      ? [
          { label: "Estimated cost", value: issue.estimated_cost ?? "—" },
          { label: "Requested budget", value: issue.requested_budget ?? "—" },
          { label: "Justification", value: issue.justification ?? "—" },
        ]
      : []),
  ];
  const hasActions = issue.permissions.allowed_transitions.length > 0;

  return (
    <div className="flex flex-col">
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
        actions={<EditIssueDialog issue={issue} />}
      />
      <div className="-mt-3 mb-6 flex flex-wrap items-end justify-between gap-4 sm:-mt-5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-sm text-muted-foreground">
            {issue.issue_number}
          </span>
          <StatusBadge status={issue.status} />
          <PriorityBadge priority={issue.priority} />
          {issue.is_delayed && <DelayedBadge />}
        </div>
        <PriorityControl issue={issue} />
      </div>
      {hasActions && (
        <section
          aria-label="Workflow actions"
          className="z-20 mb-6 flex flex-col gap-3 rounded-xl border bg-card p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between max-md:sticky max-md:bottom-0 max-md:order-last max-md:-mx-4 max-md:mt-6 max-md:mb-0 max-md:rounded-none max-md:border-x-0 max-md:border-b-0 max-md:bg-background/95 max-md:shadow-[0_-4px_16px_rgb(15_23_42/0.06)] max-md:backdrop-blur"
        >
          {issue.permissions.awaiting_chairman_approval ? (
            <p className="text-sm text-muted-foreground">
              <span className="font-medium text-foreground">
                Needs the chairman&apos;s approval.
              </span>{" "}
              Financial and critical issues are approved by the chairman. You
              can still reject it or mark it as a duplicate.
            </p>
          ) : (
            NEXT_STEP[issue.status] && (
              <p className="text-sm text-muted-foreground max-md:hidden">
                {NEXT_STEP[issue.status]}
              </p>
            )
          )}
          <WorkflowActions issue={issue} />
        </section>
      )}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-6 lg:col-span-2">
          <SectionCard title="Description">
            <p className="text-sm leading-relaxed whitespace-pre-wrap">
              {issue.description}
            </p>
          </SectionCard>
          <ImageGallery issue={issue} canDelete={canDelete} />
          <Documents issue={issue} canDelete={canDelete} />
          <Comments issue={issue} />
        </div>
        <div className="min-w-0 space-y-6">
          <SectionCard title="Details">
            <DescriptionList
              items={details}
              className="grid-cols-2 lg:grid-cols-1"
            />
          </SectionCard>
          <AssignPanel issue={issue} />
          <HistoryTimeline issueId={issue.id} />
          <AssignmentHistory issue={issue} visible={staffView} />
        </div>
      </div>
    </div>
  );
}
