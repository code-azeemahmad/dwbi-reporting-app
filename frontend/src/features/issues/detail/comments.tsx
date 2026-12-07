"use client";

import { Loader2, Lock, MessageSquare } from "lucide-react";
import { useState } from "react";

import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import { formatDateTime } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { CommentVisibility, IssueDetail } from "@/types/api";

import { useAddComment, useIssueComments } from "../api";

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
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Discussion</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {comments.isPending ? (
          <LoadingRows rows={2} label="Loading comments" />
        ) : comments.error ? (
          <ErrorState
            error={comments.error}
            onRetry={() => comments.refetch()}
          />
        ) : comments.data.length === 0 ? (
          <EmptyState icon={MessageSquare} title="No comments yet" />
        ) : (
          <ol className="space-y-3">
            {comments.data.map((c) => (
              <li
                key={c.id}
                className={cn(
                  "rounded-lg border p-3",
                  c.visibility === "internal" &&
                    "border-amber-200 bg-amber-50/60",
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
                    <span className="inline-flex items-center gap-1 rounded border border-amber-300 px-1.5 py-0.5 text-amber-900">
                      <Lock aria-hidden className="size-3" /> Internal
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
            <div className="flex flex-wrap items-center gap-2">
              {can_comment_internal && can_comment_reporter_visible && (
                <div className="w-56">
                  <label htmlFor="comment-visibility" className="sr-only">
                    Visibility
                  </label>
                  <NativeSelect
                    id="comment-visibility"
                    value={visibility}
                    onChange={(e) =>
                      setVisibility(e.target.value as CommentVisibility)
                    }
                  >
                    <option value="reporter_visible">
                      Visible to reporter
                    </option>
                    <option value="internal">Internal (staff only)</option>
                  </NativeSelect>
                </div>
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
      </CardContent>
    </Card>
  );
}
