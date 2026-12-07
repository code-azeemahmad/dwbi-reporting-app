"use client";

import { Eye, Loader2, Lock, MessageSquare } from "lucide-react";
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
import type { CommentVisibility, IssueDetail } from "@/types/api";

import { useAddComment, useIssueComments } from "../api";

const VISIBILITY_OPTIONS: {
  value: CommentVisibility;
  label: string;
  icon: typeof Eye;
}[] = [
  { value: "reporter_visible", label: "Reporter and staff", icon: Eye },
  { value: "internal", label: "Staff only", icon: Lock },
];

export function Comments({ issue }: { issue: IssueDetail }) {
  const comments = useIssueComments(issue.id);
  const add = useAddComment(issue.id);
  const { can_comment, can_comment_internal, can_comment_reporter_visible } =
    issue.permissions;
  const [content, setContent] = useState("");
  const [visibility, setVisibility] = useState<CommentVisibility>(
    can_comment_reporter_visible ? "reporter_visible" : "internal",
  );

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
              )}
            >
              <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span className="font-medium text-foreground">
                  {c.author.full_name}
                </span>
                <time dateTime={c.created_at}>
                  {formatDateTime(c.created_at)}
                </time>
                {c.visibility === "internal" && (
                  <span className="inline-flex items-center gap-1 font-medium text-[var(--tone-warning-fg)]">
                    <Lock aria-hidden className="size-3" /> Internal note
                  </span>
                )}
              </div>
              <p className="text-sm whitespace-pre-wrap">{c.content}</p>
            </li>
          ))}
        </ol>
      )}
      {can_comment && (
        <form
          className="space-y-2 border-t pt-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (!content.trim()) return;
            add.mutate(
              { content: content.trim(), visibility },
              { onSuccess: () => setContent("") },
            );
          }}
        >
          <Label htmlFor="comment">
            Add a comment
            {!can_comment_reporter_visible &&
              " (internal, visible to staff only)"}
          </Label>
          <Textarea
            id="comment"
            rows={3}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            maxLength={5000}
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            {can_comment_internal && can_comment_reporter_visible && (
              <fieldset className="flex flex-wrap items-center gap-2">
                <legend className="sr-only">Who can see this comment</legend>
                <span aria-hidden className="text-sm text-muted-foreground">
                  Visible to
                </span>
                <span className="inline-flex rounded-lg bg-muted p-1">
                  {VISIBILITY_OPTIONS.map((option) => (
                    <label
                      key={option.value}
                      className={cn(
                        "flex h-9 cursor-pointer items-center gap-1.5 rounded-md px-3 text-sm font-medium text-muted-foreground transition-colors duration-150 ease-standard has-[:focus-visible]:ring-[3px] has-[:focus-visible]:ring-ring/50 sm:h-8",
                        visibility === option.value &&
                          "bg-card text-foreground shadow-xs",
                      )}
                    >
                      <input
                        type="radio"
                        name="comment-visibility"
                        value={option.value}
                        checked={visibility === option.value}
                        onChange={() => setVisibility(option.value)}
                        className="sr-only"
                      />
                      <option.icon aria-hidden className="size-3.5" />
                      {option.label}
                    </label>
                  ))}
                </span>
              </fieldset>
            )}
            <Button type="submit" disabled={!content.trim() || add.isPending}>
              {add.isPending && (
                <Loader2 className="animate-spin" aria-hidden />
              )}
              Post comment
            </Button>
          </div>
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
