"use client";

import { Eye, Loader2, Lock, MessageSquare, Wrench } from "lucide-react";
import { useState } from "react";

import { SectionCard } from "@/components/shared/section-card";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import { formatDateTime } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type {
  CommentVisibility,
  IssueDetail,
  IssuePermissions,
} from "@/types/api";

import { useAddComment, useIssueComments } from "../api";

interface VisibilityOption {
  value: CommentVisibility;
  label: string;
  icon: typeof Eye;
}

/** Who this person can address. The first one is chosen at the start. */
export function visibilityOptions(
  permissions: IssuePermissions,
): VisibilityOption[] {
  const { can_comment_internal, can_comment_maintenance } = permissions;
  const everyone: VisibilityOption = {
    value: "reporter_visible",
    label: "Everyone on this issue",
    icon: Eye,
  };
  const maintenance: VisibilityOption = {
    value: "maintenance",
    label: can_comment_internal ? "Maintenance officer" : "Chairman",
    icon: Wrench,
  };
  // The officer mostly reports to the chairman; the chairman mostly answers the reporter.
  if (!can_comment_internal)
    return can_comment_maintenance ? [maintenance, everyone] : [everyone];
  return [
    everyone,
    ...(can_comment_maintenance ? [maintenance] : []),
    { value: "internal", label: "Chairman and admin", icon: Lock },
  ];
}

export function Comments({ issue }: { issue: IssueDetail }) {
  const comments = useIssueComments(issue.id);
  const add = useAddComment(issue.id);
  const options = visibilityOptions(issue.permissions);
  const [content, setContent] = useState("");
  const [chosen, setChosen] = useState<CommentVisibility>();
  // A choice can disappear, for example when the issue is taken back. What was written for
  // the officer must not go to everyone then, so the author has to choose again.
  const visibility =
    chosen === undefined
      ? options[0].value
      : options.find((o) => o.value === chosen)?.value;

  return (
    <SectionCard title="Discussion" bodyClassName="space-y-4">
      {comments.isPending ? (
        <LoadingRows rows={2} label="Loading comments" />
      ) : comments.error ? (
        <ErrorState error={comments.error} onRetry={() => comments.refetch()} />
      ) : comments.data.length === 0 ? (
        <EmptyState compact icon={MessageSquare} title="No comments yet" />
      ) : (
        <ol className="space-y-3">
          {comments.data.map((c) => (
            <li
              key={c.id}
              className={cn(
                "rounded-lg border p-3",
                c.visibility === "internal" &&
                  "border-[var(--tone-warning-border)] bg-[var(--tone-warning-bg)]",
                c.visibility === "maintenance" && "bg-muted/60",
              )}
            >
              <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span className="font-medium text-foreground">
                  {c.author.full_name}
                </span>
                <time dateTime={c.created_at}>
                  {formatDateTime(c.created_at)}
                </time>
                {c.visibility === "maintenance" && (
                  <span className="inline-flex items-center gap-1 font-medium">
                    <Wrench aria-hidden className="size-3" /> Chairman and
                    maintenance
                  </span>
                )}
                {c.visibility === "internal" && (
                  <span className="inline-flex items-center gap-1 font-medium text-[var(--tone-warning-fg)]">
                    <Lock aria-hidden className="size-3" /> Private note
                  </span>
                )}
              </div>
              <p className="text-sm whitespace-pre-wrap">{c.content}</p>
            </li>
          ))}
        </ol>
      )}
      {issue.permissions.can_comment && (
        <form
          className="space-y-2 border-t pt-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (!content.trim() || !visibility) return;
            // The answer can come while the next comment is being typed: keep that one.
            add.mutate(
              { content: content.trim(), visibility },
              {
                onSuccess: () =>
                  setContent((now) => (now === content ? "" : now)),
              },
            );
          }}
        >
          <Label htmlFor="comment">Add a comment</Label>
          <Textarea
            id="comment"
            rows={3}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            maxLength={5000}
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            {(options.length > 1 || !visibility) && (
              <fieldset className="flex flex-wrap items-center gap-2 max-sm:w-full">
                <legend className="sr-only">Who can see this comment</legend>
                <span aria-hidden className="text-sm text-muted-foreground">
                  Visible to
                </span>
                <span className="inline-flex flex-wrap rounded-lg bg-muted p-1 max-sm:w-full">
                  {options.map((option) => (
                    <label
                      key={option.value}
                      className={cn(
                        "flex h-10 flex-1 cursor-pointer items-center justify-center gap-1.5 rounded-md px-3 text-sm font-medium whitespace-nowrap max-sm:px-2 max-sm:text-xs text-muted-foreground transition-colors duration-150 ease-standard has-[:focus-visible]:ring-[3px] has-[:focus-visible]:ring-ring/50 mouse:h-8",
                        visibility === option.value &&
                          "bg-card text-foreground shadow-xs",
                      )}
                    >
                      <input
                        type="radio"
                        name="comment-visibility"
                        value={option.value}
                        checked={visibility === option.value}
                        onChange={() => setChosen(option.value)}
                        className="sr-only"
                      />
                      <option.icon aria-hidden className="size-3.5" />
                      {option.label}
                    </label>
                  ))}
                </span>
              </fieldset>
            )}
            <Button
              type="submit"
              className="max-sm:w-full"
              disabled={!content.trim() || !visibility || add.isPending}
            >
              {add.isPending && (
                <Loader2 className="animate-spin" aria-hidden />
              )}
              Post comment
            </Button>
          </div>
          {!visibility && (
            <p role="status" className="text-sm text-destructive">
              The maintenance officer no longer has this issue. Choose who can
              see your comment.
            </p>
          )}
          {add.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(add.error)}
            </p>
          )}
        </form>
      )}
    </SectionCard>
  );
}
